"""本机助手入口，使用设置页保存的模型配置。"""
import asyncio
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from time import monotonic
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, StrictBool, ValidationError, field_validator

from app.adapters.news_model_config import ModelUnavailable, load_config
from app.entrypoints.api.local_settings import guard, is_trusted_origin
from app.modules.chart_copilot import build_request
from app.modules import copilot_sessions as sessions
from app.modules.copilot_attachments import CopilotInputError, prepare_document_messages
from app.modules.copilot_skills import SKILLS, list_skills

router = APIRouter(prefix="/api/v1", tags=["copilot"])
SCRIPT = Path(__file__).resolve().parents[2] / "adapters" / "news_ai" / "chart.mjs"
_title_tasks: set[asyncio.Task] = set()
_copilot_limit = 0
_copilot_in_flight = 0
_copilot_semaphore: asyncio.Semaphore | None = None


def copilot_max_concurrency() -> int:
    """读取并发研究上限，默认 4。"""
    try:
        return max(1, int(os.getenv("FIRET_COPILOT_MAX_CONCURRENCY", "4")))
    except ValueError:
        return 4


def _acquire_copilot_semaphore() -> asyncio.Semaphore:
    global _copilot_limit, _copilot_semaphore
    limit = copilot_max_concurrency()
    if _copilot_semaphore is None or (_copilot_in_flight == 0 and limit != _copilot_limit):
        _copilot_limit = limit
        _copilot_semaphore = asyncio.Semaphore(limit)
    if _copilot_semaphore.locked():
        raise HTTPException(429, "当前并发研究请求过多，请稍后重试。")
    return _copilot_semaphore


def session_guard(request: Request, *, write: bool = False):
    """会话只允许受信任来源访问，写操作需要专用请求头。"""
    guard(request)
    if write and (not is_trusted_origin(request)
                  or request.headers.get("x-firet-copilot") != "1"):
        raise HTTPException(403, "仅允许本机助手修改会话。")


def _write_guard(request: Request):
    session_guard(request, write=True)


class SuggestionRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=200000)

    @field_validator("prompt")
    @classmethod
    def _non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("建议请求内容不能为空。")
        return value


class ArchiveThreadRequest(BaseModel):
    archived: StrictBool


@router.get("/copilot/threads")
def list_threads(request: Request):
    session_guard(request)
    return {"threads": sessions.list_threads()}


@router.get("/copilot/skills")
def get_skills(request: Request):
    session_guard(request)
    return {"skills": list_skills()}


@router.post("/copilot/suggestions", dependencies=[Depends(_write_guard)])
async def generate_suggestions(body: SuggestionRequest):
    """为 SDK 的建议适配器生成基于最近对话的后续问题。"""
    try:
        config = load_config()
        if not config.configured:
            raise ModelUnavailable("请先在设置中配置聊天模型。")
        config.validate()
    except ModelUnavailable as exc:
        raise HTTPException(400, str(exc)) from None
    try:
        process = await asyncio.create_subprocess_exec(
            "node", str(SCRIPT.with_name("suggestions.mjs")),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE, env=model_env(config),
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            output, _ = await asyncio.wait_for(
                process.communicate(json.dumps({"prompt": body.prompt}, ensure_ascii=False).encode()), 35)
        finally:
            if process.returncode is None:
                process.kill()
                await process.wait()
        if process.returncode:
            raise ValueError
        return json.loads(output)
    except (OSError, ValueError, asyncio.TimeoutError):
        raise HTTPException(503, "后续问题生成失败。") from None


@router.get("/copilot/threads/{thread_id}")
def get_thread(thread_id: UUID, request: Request):
    session_guard(request)
    result = sessions.get_thread(str(thread_id))
    if result is None:
        raise HTTPException(404, "会话不存在。")
    return result


@router.patch("/copilot/threads/{thread_id}", dependencies=[Depends(_write_guard)])
async def archive_thread(thread_id: UUID, body: ArchiveThreadRequest):
    if not sessions.set_archived(str(thread_id), body.archived):
        raise HTTPException(404, "会话不存在。")
    return Response(status_code=204)


@router.delete("/copilot/threads/{thread_id}")
def delete_thread(thread_id: UUID, request: Request):
    session_guard(request, write=True)
    if not sessions.delete_thread(str(thread_id)):
        raise HTTPException(404, "会话不存在。")
    return Response(status_code=204)


@router.delete("/copilot/threads/{thread_id}/messages/{message_id}")
def delete_message(thread_id: UUID, message_id: str, request: Request):
    session_guard(request, write=True)
    # SDK 可能重复删除同一条消息，已删除时同样返回成功。
    sessions.delete_message(str(thread_id), message_id)
    return Response(status_code=204)


def model_env(config):
    """密钥仅通过子进程环境传递。"""
    env = {key: os.environ[key] for key in ("PATH", "SYSTEMROOT", "TEMP", "TMP", "NODE_EXTRA_CA_CERTS") if key in os.environ}
    env.update(LLM_BASE_URL=config.base_url, LLM_API_KEY=config.api_key, LLM_MODEL=config.model)
    return env


async def generate_title(thread_id: str, question: str, config):
    """复用已配置的模型生成简短标题，失败时使用研究类别。"""
    fallback = ("技术指标分析" if re.search("指标|均线|MACD|RSI", question, re.I) else
                "新闻情绪分析" if re.search("新闻|情绪", question) else
                "行情走势分析" if re.search("行情|走势|价格|股价", question) else "市场研究")
    try:
        process = await asyncio.create_subprocess_exec(
            "node", str(SCRIPT.with_name("title.mjs")),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE, env=model_env(config),
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            stdout, _ = await asyncio.wait_for(
                process.communicate(json.dumps({"question": question[:2000]}, ensure_ascii=False).encode()), 25)
        finally:
            if process.returncode is None:
                process.kill()
                await process.wait()
        if process.returncode != 0:
            title = fallback
        else:
            title = stdout.decode().strip().strip("\"'“”‘’`# ")
            title = re.sub(r"\s+", " ", title)
            if not title or len(title) > 32 or "\n" in title:
                title = fallback
    except (OSError, UnicodeError, asyncio.TimeoutError):
        title = fallback
    await asyncio.to_thread(sessions.set_title, thread_id, title)


def track_title(task: asyncio.Task):
    """保留后台命名任务直到结束。"""
    _title_tasks.add(task)
    task.add_done_callback(_title_tasks.discard)


@router.post("/assistant")
@router.post("/chart/copilot")
async def chat(request: Request):
    """启动一次模型请求，连接结束时释放对应的子进程与并发槽位。"""
    global _copilot_in_flight
    session_guard(request, write=True)
    try:
        raw = await request.body()
        if len(raw) > 16 * 1024 * 1024:
            raise ValueError
        body = json.loads(raw)
        payload = build_request(body)
        model_payload = {**payload, "messages": await asyncio.to_thread(prepare_document_messages, payload["messages"])}
        thread_id = str(UUID(body["thread_id"])) if body.get("thread_id") else None
        regenerate = body.get("trigger") == "regenerate-message"
        if regenerate and thread_id:
            saved = sessions.get_thread(thread_id)
            question_id = payload["messages"][-1]["id"]
            if not saved or not any(m["id"] == question_id and m["role"] == "user" for m in saved["messages"]):
                raise HTTPException(404, "要重新生成的问题不存在。")
    except CopilotInputError as exc:
        raise HTTPException(400, str(exc)) from None
    except (ValueError, KeyError, TypeError, AttributeError, ValidationError):
        raise HTTPException(400, "图表或消息格式无效。") from None
    try:
        config = load_config()
        if not config.configured:
            raise ModelUnavailable("请先在设置中配置聊天模型。")
        config.validate()
    except ModelUnavailable as exc:
        raise HTTPException(400, str(exc)) from None

    semaphore = _acquire_copilot_semaphore()
    await semaphore.acquire()
    _copilot_in_flight += 1
    slot_released = False

    def release_slot():
        nonlocal slot_released
        global _copilot_in_flight
        if not slot_released:
            slot_released = True
            _copilot_in_flight = max(0, _copilot_in_flight - 1)
            semaphore.release()

    # 仅把配置传给本次子进程，密钥不会进入浏览器或命令行。
    env = model_env(config)
    env.update(FIRET_PYTHON=sys.executable, FIRET_BACK_DIR=str(Path(__file__).resolve().parents[3]))
    process = None
    try:
        process = await asyncio.create_subprocess_exec(
            "node", str(SCRIPT),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL, env=env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        assert process.stdin is not None and process.stdout is not None
        process.stdin.write(json.dumps(model_payload, ensure_ascii=False).encode())
        await process.stdin.drain()
        process.stdin.close()
        await process.stdin.wait_closed()
    except OSError:
        if process is not None and process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            await process.wait()
        release_slot()
        raise HTTPException(503, "无法启动 AI SDK，请检查后端 Node.js 和依赖。") from None

    try:
        if thread_id:
            question = payload["messages"][-1]
            if regenerate:
                # SDK 重新生成时只发送到对应的用户消息，旧分支不再恢复到会话中。
                sessions.delete_after(thread_id, question["id"])
            skill = SKILLS.get(body.get("skill_id"))
            if skill:
                question["metadata"] = {"skillId": body["skill_id"], "skillName": skill["name"]}
            is_new = sessions.begin_thread(thread_id)
            sessions.save_message(thread_id, question)
            if is_new:
                title_text = next((part["text"] for part in question["parts"] if part["type"] == "text"), "附件分析")
                track_title(asyncio.create_task(generate_title(
                    thread_id, title_text, config)))
    except BaseException:
        if process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            await process.wait()
        release_slot()
        raise

    async def chunks():
        pending = b""
        answer_id = None
        parts: dict[str, dict] = {}
        last_saved = 0.0

        def save_answer():
            """增量定期落盘，断开连接时也保留已收到的内容。"""
            nonlocal last_saved
            if thread_id and answer_id and parts:
                sessions.save_message(thread_id, {
                    "id": answer_id, "role": "assistant",
                    "parts": list(parts.values()),
                })
                last_saved = monotonic()

        try:
            assert process.stdout is not None
            while chunk := await process.stdout.read(4096):
                # 按 SSE 行解析文本增量，保留与界面一致的消息编号。
                pending += chunk
                lines = pending.split(b"\n")
                pending = lines.pop()
                for line in lines:
                    if not line.startswith(b"data: "):
                        continue
                    try:
                        event = json.loads(line[6:])
                    except (ValueError, UnicodeError):
                        continue
                    if event.get("type") == "start":
                        answer_id = event.get("messageId")
                    elif event.get("type") == "reasoning-start":
                        key = "reasoning:" + str(event["id"])
                        parts[key] = {"type": "reasoning", "id": event["id"], "text": "", "state": "streaming"}
                    elif event.get("type") == "reasoning-delta" and isinstance(event.get("delta"), str):
                        part = parts.get("reasoning:" + str(event["id"]))
                        if part:
                            part["text"] += event["delta"]
                    elif event.get("type") == "reasoning-end":
                        part = parts.get("reasoning:" + str(event["id"]))
                        if part:
                            part["state"] = "done"
                    elif event.get("type") == "text-delta" and isinstance(event.get("delta"), str):
                        key = "text:" + str(event.get("id", "text"))
                        part = parts.setdefault(key, {"type": "text", "text": "", "state": "done"})
                        part["text"] += event["delta"]
                    elif event.get("type") == "tool-input-available":
                        call_id = event["toolCallId"]
                        parts[call_id] = {"type": "tool-" + event["toolName"], "toolCallId": call_id,
                                          "state": "input-available", "input": event.get("input", {})}
                    elif event.get("type") in ("tool-output-available", "tool-output-error"):
                        part = parts.get(event["toolCallId"])
                        if part:
                            if event["type"] == "tool-output-available":
                                part.update(state="output-available", output=event.get("output"))
                            else:
                                part.update(state="output-error", errorText=event.get("errorText", "工具执行失败。"))
                if parts and monotonic() - last_saved >= 0.75:
                    save_answer()
                yield chunk
        finally:
            try:
                if process.returncode is None:
                    try:
                        process.terminate()
                    except ProcessLookupError:
                        pass
                    try:
                        await asyncio.wait_for(process.wait(), timeout=2.0)
                    except asyncio.TimeoutError:
                        try:
                            process.kill()
                        except ProcessLookupError:
                            pass
                        await process.wait()
                else:
                    await process.wait()
            finally:
                save_answer()
                release_slot()

    return StreamingResponse(chunks(), media_type="text/event-stream", headers={
        "x-vercel-ai-ui-message-stream": "v1", "Cache-Control": "no-store", "X-Accel-Buffering": "no",
    })
