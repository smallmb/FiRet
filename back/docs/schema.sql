-- FiReT PostgreSQL 17 建库脚本
-- 从空库执行全部 Alembic 迁移生成，包含必要的初始化字典和迁移版本。
-- 仅用于全新空数据库。已有数据库请先备份，再使用 Alembic 升级。

BEGIN;
--
-- PostgreSQL database dump
--


-- Dumped from database version 17.11
-- Dumped by pg_dump version 17.11

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: alembic_version; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.alembic_version (
    version_num character varying(32) NOT NULL
);


--
-- Name: TABLE alembic_version; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.alembic_version IS 'Alembic 数据库迁移版本记录，由迁移工具自动维护。';


--
-- Name: COLUMN alembic_version.version_num; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.alembic_version.version_num IS '当前已应用的数据库结构迁移版本号。';


--
-- Name: collector_fuyao_task; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.collector_fuyao_task (
    capability character varying(24) NOT NULL,
    symbol character varying(32) NOT NULL,
    priority integer DEFAULT 100 NOT NULL,
    next_run_at timestamp with time zone DEFAULT now() NOT NULL,
    status character varying(16) DEFAULT 'pending'::character varying NOT NULL,
    attempts integer DEFAULT 0 NOT NULL,
    cursor text,
    last_success_at timestamp with time zone,
    last_error character varying(64),
    rows_written bigint DEFAULT '0'::bigint NOT NULL
);


--
-- Name: collector_task; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.collector_task (
    symbol character varying(32) NOT NULL,
    kind character varying(32) NOT NULL,
    market character varying(8) NOT NULL,
    priority integer NOT NULL,
    status character varying(16) DEFAULT 'pending'::character varying NOT NULL,
    attempts integer DEFAULT 0 NOT NULL,
    rows_written bigint DEFAULT '0'::bigint NOT NULL,
    next_run_at timestamp with time zone DEFAULT now() NOT NULL,
    lease_token uuid,
    lease_until timestamp with time zone,
    last_started_at timestamp with time zone,
    completed_at timestamp with time zone,
    last_success_at timestamp with time zone,
    last_error text,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_collector_task_counts CHECK (((attempts >= 0) AND (rows_written >= 0))),
    CONSTRAINT ck_collector_task_lease CHECK (((((status)::text = 'running'::text) AND (lease_token IS NOT NULL) AND (lease_until IS NOT NULL)) OR (((status)::text <> 'running'::text) AND (lease_token IS NULL) AND (lease_until IS NULL)))),
    CONSTRAINT ck_collector_task_status CHECK (((status)::text = ANY ((ARRAY['pending'::character varying, 'running'::character varying, 'retry'::character varying, 'done'::character varying, 'empty'::character varying, 'dead'::character varying])::text[])))
);


--
-- Name: TABLE collector_task; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.collector_task IS '采集任务队列表，管理证券采集任务的优先级、执行租约、重试及完成状态。';


--
-- Name: COLUMN collector_task.symbol; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.collector_task.symbol IS '采集任务目标证券的系统代码。';


--
-- Name: COLUMN collector_task.kind; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.collector_task.kind IS '采集任务类型。';


--
-- Name: COLUMN collector_task.market; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.collector_task.market IS '任务所属市场代码。';


--
-- Name: COLUMN collector_task.priority; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.collector_task.priority IS '任务调度优先级，具体排序规则由采集调度器决定。';


--
-- Name: COLUMN collector_task.status; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.collector_task.status IS '任务当前状态，例如待执行、运行中、成功或失败。';


--
-- Name: COLUMN collector_task.attempts; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.collector_task.attempts IS '任务已执行或重试的次数。';


--
-- Name: COLUMN collector_task.rows_written; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.collector_task.rows_written IS '任务已成功写入的数据行数。';


--
-- Name: COLUMN collector_task.next_run_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.collector_task.next_run_at IS '任务下次允许执行的时间。';


--
-- Name: COLUMN collector_task.lease_token; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.collector_task.lease_token IS '当前执行者持有的任务租约标识。';


--
-- Name: COLUMN collector_task.lease_until; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.collector_task.lease_until IS '当前任务租约的到期时间。';


--
-- Name: COLUMN collector_task.last_started_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.collector_task.last_started_at IS '任务最近一次开始执行的时间。';


--
-- Name: COLUMN collector_task.completed_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.collector_task.completed_at IS '任务最近一次结束执行的时间。';


--
-- Name: COLUMN collector_task.last_success_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.collector_task.last_success_at IS '任务最近一次成功完成的时间。';


--
-- Name: COLUMN collector_task.last_error; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.collector_task.last_error IS '任务最近一次失败的错误摘要。';


--
-- Name: COLUMN collector_task.updated_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.collector_task.updated_at IS '任务记录最近一次更新的时间。';


--
-- Name: dim_a_stock; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.dim_a_stock (
    symbol character varying(24) NOT NULL,
    code character varying(12) NOT NULL,
    market character varying(8) NOT NULL,
    name character varying(120) NOT NULL,
    exchange character varying(32) NOT NULL,
    currency character varying(8) NOT NULL,
    sector character varying(120),
    industry character varying(120),
    is_active boolean NOT NULL,
    source character varying(80) NOT NULL,
    fetched_at timestamp with time zone NOT NULL
);


--
-- Name: TABLE dim_a_stock; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.dim_a_stock IS 'A 股证券维度表，存放代码、名称、交易所、币种和行业等相对稳定资料。';


--
-- Name: COLUMN dim_a_stock.symbol; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_a_stock.symbol IS '系统内证券唯一标识。';


--
-- Name: COLUMN dim_a_stock.code; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_a_stock.code IS '证券代码。';


--
-- Name: COLUMN dim_a_stock.market; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_a_stock.market IS '交易市场代码。';


--
-- Name: COLUMN dim_a_stock.name; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_a_stock.name IS '证券名称。';


--
-- Name: COLUMN dim_a_stock.exchange; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_a_stock.exchange IS '所属交易所名称。';


--
-- Name: COLUMN dim_a_stock.currency; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_a_stock.currency IS '报价币种代码。';


--
-- Name: COLUMN dim_a_stock.sector; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_a_stock.sector IS '所属板块。';


--
-- Name: COLUMN dim_a_stock.industry; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_a_stock.industry IS '所属行业。';


--
-- Name: COLUMN dim_a_stock.is_active; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_a_stock.is_active IS '证券是否处于有效状态。';


--
-- Name: COLUMN dim_a_stock.source; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_a_stock.source IS '维度资料来源。';


--
-- Name: COLUMN dim_a_stock.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_a_stock.fetched_at IS '最近一次采集时间。';


--
-- Name: dim_company_profile; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.dim_company_profile (
    instrument_id bigint NOT NULL,
    legal_name character varying(300),
    english_name character varying(300),
    website text,
    founded_on date,
    headquarters character varying(500),
    industry character varying(160),
    employee_count integer,
    description text,
    source_api character varying(100) NOT NULL,
    fetched_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: TABLE dim_company_profile; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.dim_company_profile IS '公司档案维度表，保存发行人名称、官网、行业及其他相对稳定的公司资料。';


--
-- Name: COLUMN dim_company_profile.instrument_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_company_profile.instrument_id IS '关联统一证券维度的证券主键。';


--
-- Name: COLUMN dim_company_profile.legal_name; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_company_profile.legal_name IS '公司注册或法定名称。';


--
-- Name: COLUMN dim_company_profile.english_name; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_company_profile.english_name IS '公司英文名称。';


--
-- Name: COLUMN dim_company_profile.website; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_company_profile.website IS '公司官方网站地址。';


--
-- Name: COLUMN dim_company_profile.founded_on; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_company_profile.founded_on IS '公司成立日期。';


--
-- Name: COLUMN dim_company_profile.headquarters; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_company_profile.headquarters IS '公司总部所在地。';


--
-- Name: COLUMN dim_company_profile.industry; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_company_profile.industry IS '来源提供的公司当前行业名称。';


--
-- Name: COLUMN dim_company_profile.employee_count; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_company_profile.employee_count IS '来源提供的公司员工人数。';


--
-- Name: COLUMN dim_company_profile.description; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_company_profile.description IS '公司业务简介或来源说明。';


--
-- Name: COLUMN dim_company_profile.source_api; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_company_profile.source_api IS '公司档案数据来源接口标识。';


--
-- Name: COLUMN dim_company_profile.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_company_profile.fetched_at IS '本系统获取或更新公司档案的时间。';


--
-- Name: dim_financial_metric; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.dim_financial_metric (
    metric_code character varying(64) NOT NULL,
    metric_name character varying(120) NOT NULL,
    statement_type character varying(24) NOT NULL,
    default_unit character varying(24) NOT NULL,
    description text,
    is_derived boolean NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: TABLE dim_financial_metric; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.dim_financial_metric IS '财务指标字典表，统一营业收入、利润、资产和每股收益等指标口径。';


--
-- Name: COLUMN dim_financial_metric.metric_code; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_financial_metric.metric_code IS '稳定的财务指标代码。';


--
-- Name: COLUMN dim_financial_metric.metric_name; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_financial_metric.metric_name IS '财务指标中文名称。';


--
-- Name: COLUMN dim_financial_metric.statement_type; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_financial_metric.statement_type IS '指标所属报表类别，例如利润表、资产负债表或现金流量表。';


--
-- Name: COLUMN dim_financial_metric.default_unit; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_financial_metric.default_unit IS '该指标的标准单位，例如 CNY、股或百分比。';


--
-- Name: COLUMN dim_financial_metric.description; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_financial_metric.description IS '指标口径和计算说明。';


--
-- Name: COLUMN dim_financial_metric.is_derived; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_financial_metric.is_derived IS '是否由其他原始财务字段计算得到。';


--
-- Name: COLUMN dim_financial_metric.created_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_financial_metric.created_at IS '指标定义创建时间。';


--
-- Name: dim_hk_index; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.dim_hk_index (
    symbol character varying(24) NOT NULL,
    code character varying(16) NOT NULL,
    market character varying(8) NOT NULL,
    name character varying(120) NOT NULL,
    display_name character varying(120),
    category character varying(32),
    currency character varying(8) NOT NULL,
    source character varying(80) NOT NULL,
    fetched_at timestamp with time zone NOT NULL
);


--
-- Name: TABLE dim_hk_index; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.dim_hk_index IS '中国香港指数维度表，存放恒生及其他香港市场指数资料。';


--
-- Name: COLUMN dim_hk_index.symbol; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_hk_index.symbol IS '系统内指数唯一标识。';


--
-- Name: COLUMN dim_hk_index.code; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_hk_index.code IS '指数代码。';


--
-- Name: COLUMN dim_hk_index.market; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_hk_index.market IS '指数所属市场或编制机构代码。';


--
-- Name: COLUMN dim_hk_index.name; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_hk_index.name IS '指数名称。';


--
-- Name: COLUMN dim_hk_index.display_name; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_hk_index.display_name IS '本项目采用的展示名称。';


--
-- Name: COLUMN dim_hk_index.category; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_hk_index.category IS '指数分类，例如宽基、行业或规模指数。';


--
-- Name: COLUMN dim_hk_index.currency; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_hk_index.currency IS '指数显示单位或币种代码。';


--
-- Name: COLUMN dim_hk_index.source; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_hk_index.source IS '指数维度资料来源。';


--
-- Name: COLUMN dim_hk_index.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_hk_index.fetched_at IS '最近一次采集时间。';


--
-- Name: dim_hk_stock; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.dim_hk_stock (
    symbol character varying(24) NOT NULL,
    code character varying(12) NOT NULL,
    market character varying(8) NOT NULL,
    name character varying(120) NOT NULL,
    exchange character varying(32) NOT NULL,
    currency character varying(8) NOT NULL,
    sector character varying(120),
    industry character varying(120),
    is_active boolean NOT NULL,
    source character varying(80) NOT NULL,
    fetched_at timestamp with time zone NOT NULL
);


--
-- Name: TABLE dim_hk_stock; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.dim_hk_stock IS '港股证券维度表，存放代码、名称、交易所、币种和行业等相对稳定资料。';


--
-- Name: COLUMN dim_hk_stock.symbol; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_hk_stock.symbol IS '系统内证券唯一标识。';


--
-- Name: COLUMN dim_hk_stock.code; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_hk_stock.code IS '证券代码。';


--
-- Name: COLUMN dim_hk_stock.market; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_hk_stock.market IS '交易市场代码。';


--
-- Name: COLUMN dim_hk_stock.name; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_hk_stock.name IS '证券名称。';


--
-- Name: COLUMN dim_hk_stock.exchange; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_hk_stock.exchange IS '所属交易所名称。';


--
-- Name: COLUMN dim_hk_stock.currency; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_hk_stock.currency IS '报价币种代码。';


--
-- Name: COLUMN dim_hk_stock.sector; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_hk_stock.sector IS '所属板块。';


--
-- Name: COLUMN dim_hk_stock.industry; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_hk_stock.industry IS '所属行业。';


--
-- Name: COLUMN dim_hk_stock.is_active; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_hk_stock.is_active IS '证券是否处于有效状态。';


--
-- Name: COLUMN dim_hk_stock.source; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_hk_stock.source IS '维度资料来源。';


--
-- Name: COLUMN dim_hk_stock.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_hk_stock.fetched_at IS '最近一次采集时间。';


--
-- Name: dim_industry; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.dim_industry (
    industry_id bigint NOT NULL,
    scheme_code character varying(48) NOT NULL,
    name text NOT NULL,
    parent_id bigint,
    node_type character varying(16) DEFAULT 'category'::character varying NOT NULL,
    source_code character varying(128),
    name_en text,
    description text,
    display_order integer,
    valid_from date,
    valid_to date,
    is_active boolean DEFAULT true NOT NULL,
    CONSTRAINT ck_dim_industry_node_type CHECK (((node_type)::text = ANY ((ARRAY['sector'::character varying, 'industry'::character varying, 'category'::character varying])::text[]))),
    CONSTRAINT ck_dim_industry_valid_range CHECK (((valid_to IS NULL) OR (valid_from IS NULL) OR (valid_to > valid_from)))
);


--
-- Name: TABLE dim_industry; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.dim_industry IS '行业分类节点维度表，使用父子层级统一保存板块、行业及旧分类节点。';


--
-- Name: COLUMN dim_industry.industry_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_industry.industry_id IS '板块、行业或旧分类节点的主键。';


--
-- Name: COLUMN dim_industry.scheme_code; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_industry.scheme_code IS '该分类节点所属的分类方案代码。';


--
-- Name: COLUMN dim_industry.name; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_industry.name IS '分类节点名称。';


--
-- Name: COLUMN dim_industry.parent_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_industry.parent_id IS '父分类节点主键；行业节点通常指向所属板块。';


--
-- Name: COLUMN dim_industry.node_type; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_industry.node_type IS '分类节点层级：sector 为板块，industry 为行业，category 为旧分类节点。';


--
-- Name: COLUMN dim_industry.source_code; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_industry.source_code IS '分类来源提供的稳定节点代码。';


--
-- Name: COLUMN dim_industry.name_en; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_industry.name_en IS '分类节点英文名称。';


--
-- Name: COLUMN dim_industry.description; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_industry.description IS '分类节点的业务说明。';


--
-- Name: COLUMN dim_industry.display_order; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_industry.display_order IS '分类节点在页面中的展示顺序。';


--
-- Name: COLUMN dim_industry.valid_from; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_industry.valid_from IS '来源明确提供的分类节点生效日期。';


--
-- Name: COLUMN dim_industry.valid_to; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_industry.valid_to IS '来源明确提供的分类节点失效日期。';


--
-- Name: COLUMN dim_industry.is_active; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_industry.is_active IS '该分类节点当前是否有效。';


--
-- Name: dim_industry_industry_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.dim_industry_industry_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: dim_industry_industry_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.dim_industry_industry_id_seq OWNED BY public.dim_industry.industry_id;


--
-- Name: dim_industry_scheme; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.dim_industry_scheme (
    scheme_code character varying(48) NOT NULL,
    name text NOT NULL,
    source text NOT NULL,
    market_scope character varying(16),
    taxonomy_version text,
    locale character varying(16),
    methodology text,
    source_url text,
    last_synced_at timestamp with time zone,
    is_active boolean DEFAULT true NOT NULL
);


--
-- Name: TABLE dim_industry_scheme; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.dim_industry_scheme IS '分类方案维度表，登记分类体系来源、适用市场、语言、版本和同步状态。';


--
-- Name: COLUMN dim_industry_scheme.scheme_code; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_industry_scheme.scheme_code IS '分类方案的稳定代码，例如 tradingview_cn 或 hk_em_profile。';


--
-- Name: COLUMN dim_industry_scheme.name; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_industry_scheme.name IS '分类方案的显示名称。';


--
-- Name: COLUMN dim_industry_scheme.source; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_industry_scheme.source IS '分类数据提供方或分类体系名称。';


--
-- Name: COLUMN dim_industry_scheme.market_scope; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_industry_scheme.market_scope IS '该分类方案适用的市场范围，例如 CN 或 HK。';


--
-- Name: COLUMN dim_industry_scheme.taxonomy_version; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_industry_scheme.taxonomy_version IS '来源提供的分类版本；没有正式版本时可记录本地快照标识。';


--
-- Name: COLUMN dim_industry_scheme.locale; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_industry_scheme.locale IS '分类名称所使用的语言区域，例如 zh-CN。';


--
-- Name: COLUMN dim_industry_scheme.methodology; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_industry_scheme.methodology IS '分类口径、来源规则或节点映射方法说明。';


--
-- Name: COLUMN dim_industry_scheme.source_url; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_industry_scheme.source_url IS '分类方案对应的来源页面或数据文件地址。';


--
-- Name: COLUMN dim_industry_scheme.last_synced_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_industry_scheme.last_synced_at IS '本系统最近一次成功同步该分类方案的时间。';


--
-- Name: COLUMN dim_industry_scheme.is_active; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_industry_scheme.is_active IS '该分类方案当前是否启用。';


--
-- Name: dim_instrument; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.dim_instrument (
    instrument_id bigint NOT NULL,
    symbol character varying(24) NOT NULL,
    instrument_type character varying(12) NOT NULL,
    security_kind character varying(24) DEFAULT 'unknown'::character varying NOT NULL,
    market character varying(8) NOT NULL,
    name character varying(120) NOT NULL,
    currency character varying(8) NOT NULL,
    is_active boolean NOT NULL,
    source character varying(80) NOT NULL,
    fetched_at timestamp with time zone NOT NULL
);


--
-- Name: TABLE dim_instrument; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.dim_instrument IS '统一证券维度表，为股票、指数、财务、新闻和分析结果提供跨市场标识。';


--
-- Name: COLUMN dim_instrument.instrument_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_instrument.instrument_id IS '统一证券维度主键。';


--
-- Name: COLUMN dim_instrument.symbol; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_instrument.symbol IS '带交易所前缀的系统证券代码。';


--
-- Name: COLUMN dim_instrument.instrument_type; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_instrument.instrument_type IS '证券类型，取 stock 或 index。';


--
-- Name: COLUMN dim_instrument.security_kind; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_instrument.security_kind IS '证券细分类型，例如公司股票、ETF、杠杆基金、指数或未知类型。';


--
-- Name: COLUMN dim_instrument.market; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_instrument.market IS '市场范围，取 CN 或 HK。';


--
-- Name: COLUMN dim_instrument.name; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_instrument.name IS '证券或指数的来源名称。';


--
-- Name: COLUMN dim_instrument.currency; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_instrument.currency IS '报价币种或指数计价单位。';


--
-- Name: COLUMN dim_instrument.is_active; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_instrument.is_active IS '证券是否仍在维护范围内。';


--
-- Name: COLUMN dim_instrument.source; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_instrument.source IS '统一证券资料来源。';


--
-- Name: COLUMN dim_instrument.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_instrument.fetched_at IS '最近一次更新统一证券资料的时间。';


--
-- Name: dim_instrument_instrument_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.dim_instrument_instrument_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: dim_instrument_instrument_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.dim_instrument_instrument_id_seq OWNED BY public.dim_instrument.instrument_id;


--
-- Name: dim_macro_indicator; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.dim_macro_indicator (
    code character varying(48) NOT NULL,
    name text NOT NULL,
    unit text NOT NULL,
    frequency text NOT NULL,
    source_api text NOT NULL
);


--
-- Name: TABLE dim_macro_indicator; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.dim_macro_indicator IS '宏观指标维度表，定义宏观指标代码、名称、单位、频率和数据来源。';


--
-- Name: COLUMN dim_macro_indicator.code; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_macro_indicator.code IS '宏观指标的稳定代码。';


--
-- Name: COLUMN dim_macro_indicator.name; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_macro_indicator.name IS '宏观指标显示名称。';


--
-- Name: COLUMN dim_macro_indicator.unit; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_macro_indicator.unit IS '宏观指标数值的计量单位。';


--
-- Name: COLUMN dim_macro_indicator.frequency; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_macro_indicator.frequency IS '宏观指标的统计频率，例如月度或季度。';


--
-- Name: COLUMN dim_macro_indicator.source_api; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_macro_indicator.source_api IS '宏观指标数据来源接口标识。';


--
-- Name: dim_mainland_index; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.dim_mainland_index (
    symbol character varying(24) NOT NULL,
    code character varying(16) NOT NULL,
    market character varying(8) NOT NULL,
    name character varying(120) NOT NULL,
    display_name character varying(120),
    category character varying(32),
    currency character varying(8) NOT NULL,
    source character varying(80) NOT NULL,
    fetched_at timestamp with time zone NOT NULL
);


--
-- Name: TABLE dim_mainland_index; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.dim_mainland_index IS '中国大陆指数维度表，覆盖上证、深证、中证及其他大陆指数。';


--
-- Name: COLUMN dim_mainland_index.symbol; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_mainland_index.symbol IS '系统内指数唯一标识。';


--
-- Name: COLUMN dim_mainland_index.code; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_mainland_index.code IS '指数代码。';


--
-- Name: COLUMN dim_mainland_index.market; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_mainland_index.market IS '指数所属市场或编制机构代码。';


--
-- Name: COLUMN dim_mainland_index.name; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_mainland_index.name IS '指数名称。';


--
-- Name: COLUMN dim_mainland_index.display_name; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_mainland_index.display_name IS '本项目采用的展示名称。';


--
-- Name: COLUMN dim_mainland_index.category; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_mainland_index.category IS '指数分类，例如宽基、行业或规模指数。';


--
-- Name: COLUMN dim_mainland_index.currency; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_mainland_index.currency IS '指数显示单位或币种代码。';


--
-- Name: COLUMN dim_mainland_index.source; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_mainland_index.source IS '指数维度资料来源。';


--
-- Name: COLUMN dim_mainland_index.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_mainland_index.fetched_at IS '最近一次采集时间。';


--
-- Name: dim_news_source; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.dim_news_source (
    source_id bigint NOT NULL,
    source_code character varying(64) NOT NULL,
    source_name character varying(120) NOT NULL,
    provider_type character varying(24) NOT NULL,
    market_scope character varying(8) NOT NULL,
    feed_url text NOT NULL,
    is_enabled boolean NOT NULL,
    refresh_minutes integer NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_news_source_market_scope CHECK (((market_scope)::text = ANY ((ARRAY['CN'::character varying, 'HK'::character varying, 'BOTH'::character varying])::text[])))
);


--
-- Name: TABLE dim_news_source; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.dim_news_source IS '新闻来源维度表，登记来源类型、订阅地址、适用市场和启用状态。';


--
-- Name: COLUMN dim_news_source.source_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_news_source.source_id IS '新闻来源记录主键。';


--
-- Name: COLUMN dim_news_source.source_code; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_news_source.source_code IS '项目内稳定使用的新闻来源代码。';


--
-- Name: COLUMN dim_news_source.source_name; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_news_source.source_name IS '新闻来源显示名称。';


--
-- Name: COLUMN dim_news_source.provider_type; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_news_source.provider_type IS '接入类型，例如 RSSHub 或 official_rss。';


--
-- Name: COLUMN dim_news_source.market_scope; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_news_source.market_scope IS '来源适用市场，取 CN、HK 或 BOTH。';


--
-- Name: COLUMN dim_news_source.feed_url; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_news_source.feed_url IS '完整 RSS、Atom 或 RSSHub 订阅地址。';


--
-- Name: COLUMN dim_news_source.is_enabled; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_news_source.is_enabled IS '是否启用该来源的新闻同步。';


--
-- Name: COLUMN dim_news_source.refresh_minutes; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_news_source.refresh_minutes IS '建议的新闻同步间隔，单位为分钟。';


--
-- Name: COLUMN dim_news_source.created_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_news_source.created_at IS '新闻来源配置创建时间。';


--
-- Name: COLUMN dim_news_source.updated_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_news_source.updated_at IS '新闻来源配置最近修改时间。';


--
-- Name: dim_news_source_source_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.dim_news_source_source_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: dim_news_source_source_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.dim_news_source_source_id_seq OWNED BY public.dim_news_source.source_id;


--
-- Name: dim_security_listing; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.dim_security_listing (
    instrument_id bigint NOT NULL,
    listing_date date,
    isin character varying(20),
    security_type character varying(80),
    board character varying(80),
    board_lot integer,
    source_api character varying(100) NOT NULL,
    fetched_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: TABLE dim_security_listing; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.dim_security_listing IS '证券上市资料维度表，保存上市日期、ISIN、证券类型、上市板块和每手股数。';


--
-- Name: COLUMN dim_security_listing.instrument_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_security_listing.instrument_id IS '关联统一证券维度的证券主键。';


--
-- Name: COLUMN dim_security_listing.listing_date; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_security_listing.listing_date IS '证券上市日期。';


--
-- Name: COLUMN dim_security_listing.isin; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_security_listing.isin IS '国际证券识别编码。';


--
-- Name: COLUMN dim_security_listing.security_type; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_security_listing.security_type IS '来源提供的证券类别。';


--
-- Name: COLUMN dim_security_listing.board; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_security_listing.board IS '证券上市板块或交易板块名称。';


--
-- Name: COLUMN dim_security_listing.board_lot; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_security_listing.board_lot IS '港股每手股数；不适用或未知时为空。';


--
-- Name: COLUMN dim_security_listing.source_api; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_security_listing.source_api IS '上市资料数据来源接口标识。';


--
-- Name: COLUMN dim_security_listing.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.dim_security_listing.fetched_at IS '本系统获取或更新上市资料的时间。';


--
-- Name: fact_a_stock_daily_bar; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_a_stock_daily_bar (
    symbol character varying(24) NOT NULL,
    id integer NOT NULL,
    trade_date date NOT NULL,
    adjust_mode character varying(8) NOT NULL,
    open numeric(24,8) NOT NULL,
    high numeric(24,8) NOT NULL,
    low numeric(24,8) NOT NULL,
    close numeric(24,8) NOT NULL,
    volume numeric(28,4) NOT NULL,
    turnover numeric(28,4) NOT NULL,
    currency character varying(8) NOT NULL,
    volume_unit character varying(12) NOT NULL,
    provider character varying(80) NOT NULL,
    source_api character varying(80) NOT NULL,
    fetched_at timestamp with time zone NOT NULL
);


--
-- Name: TABLE fact_a_stock_daily_bar; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.fact_a_stock_daily_bar IS 'A 股日 K 事实表，以股票、交易日和复权口径保证唯一。';


--
-- Name: COLUMN fact_a_stock_daily_bar.symbol; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_daily_bar.symbol IS '关联 A 股维度。';


--
-- Name: COLUMN fact_a_stock_daily_bar.id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_daily_bar.id IS '日 K 事实记录主键。';


--
-- Name: COLUMN fact_a_stock_daily_bar.trade_date; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_daily_bar.trade_date IS '交易日期。';


--
-- Name: COLUMN fact_a_stock_daily_bar.adjust_mode; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_daily_bar.adjust_mode IS '价格复权方式。';


--
-- Name: COLUMN fact_a_stock_daily_bar.open; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_daily_bar.open IS '开盘价。';


--
-- Name: COLUMN fact_a_stock_daily_bar.high; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_daily_bar.high IS '最高价。';


--
-- Name: COLUMN fact_a_stock_daily_bar.low; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_daily_bar.low IS '最低价。';


--
-- Name: COLUMN fact_a_stock_daily_bar.close; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_daily_bar.close IS '收盘价。';


--
-- Name: COLUMN fact_a_stock_daily_bar.volume; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_daily_bar.volume IS '成交量。';


--
-- Name: COLUMN fact_a_stock_daily_bar.turnover; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_daily_bar.turnover IS '成交额。';


--
-- Name: COLUMN fact_a_stock_daily_bar.currency; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_daily_bar.currency IS '价格和成交额币种。';


--
-- Name: COLUMN fact_a_stock_daily_bar.volume_unit; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_daily_bar.volume_unit IS '成交量单位。';


--
-- Name: COLUMN fact_a_stock_daily_bar.provider; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_daily_bar.provider IS '行情数据提供方。';


--
-- Name: COLUMN fact_a_stock_daily_bar.source_api; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_daily_bar.source_api IS '行情来源接口标识。';


--
-- Name: COLUMN fact_a_stock_daily_bar.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_daily_bar.fetched_at IS '本系统采集或更新该行的时间。';


--
-- Name: fact_a_stock_daily_bar_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.fact_a_stock_daily_bar_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: fact_a_stock_daily_bar_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.fact_a_stock_daily_bar_id_seq OWNED BY public.fact_a_stock_daily_bar.id;


--
-- Name: fact_a_stock_intraday_bar; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_a_stock_intraday_bar (
    symbol character varying(24) NOT NULL,
    id integer NOT NULL,
    trade_date date NOT NULL,
    bar_time timestamp with time zone NOT NULL,
    open numeric(24,8),
    high numeric(24,8) NOT NULL,
    low numeric(24,8) NOT NULL,
    close numeric(24,8) NOT NULL,
    volume numeric(28,4) NOT NULL,
    turnover numeric(28,4) NOT NULL,
    average numeric(24,8),
    currency character varying(8) NOT NULL,
    volume_unit character varying(12) NOT NULL,
    provider character varying(80) NOT NULL,
    source_api character varying(80) NOT NULL,
    fetched_at timestamp with time zone NOT NULL
);


--
-- Name: TABLE fact_a_stock_intraday_bar; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.fact_a_stock_intraday_bar IS 'A 股分钟行情事实表，按股票和分钟时间去重。';


--
-- Name: COLUMN fact_a_stock_intraday_bar.symbol; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_intraday_bar.symbol IS '关联 A 股维度。';


--
-- Name: COLUMN fact_a_stock_intraday_bar.id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_intraday_bar.id IS '分钟事实记录主键。';


--
-- Name: COLUMN fact_a_stock_intraday_bar.trade_date; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_intraday_bar.trade_date IS '交易日期。';


--
-- Name: COLUMN fact_a_stock_intraday_bar.bar_time; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_intraday_bar.bar_time IS '分钟行情时间戳。';


--
-- Name: COLUMN fact_a_stock_intraday_bar.open; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_intraday_bar.open IS '分钟开盘价或点位。';


--
-- Name: COLUMN fact_a_stock_intraday_bar.high; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_intraday_bar.high IS '分钟最高价或点位。';


--
-- Name: COLUMN fact_a_stock_intraday_bar.low; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_intraday_bar.low IS '分钟最低价或点位。';


--
-- Name: COLUMN fact_a_stock_intraday_bar.close; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_intraday_bar.close IS '分钟收盘价或点位。';


--
-- Name: COLUMN fact_a_stock_intraday_bar.volume; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_intraday_bar.volume IS '分钟成交量。';


--
-- Name: COLUMN fact_a_stock_intraday_bar.turnover; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_intraday_bar.turnover IS '分钟成交额。';


--
-- Name: COLUMN fact_a_stock_intraday_bar.average; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_intraday_bar.average IS '来源提供的分钟均价。';


--
-- Name: COLUMN fact_a_stock_intraday_bar.currency; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_intraday_bar.currency IS '币种或指数单位。';


--
-- Name: COLUMN fact_a_stock_intraday_bar.volume_unit; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_intraday_bar.volume_unit IS '成交量单位。';


--
-- Name: COLUMN fact_a_stock_intraday_bar.provider; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_intraday_bar.provider IS '行情数据提供方。';


--
-- Name: COLUMN fact_a_stock_intraday_bar.source_api; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_intraday_bar.source_api IS '行情来源接口标识。';


--
-- Name: COLUMN fact_a_stock_intraday_bar.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_intraday_bar.fetched_at IS '本系统采集或更新该行的时间。';


--
-- Name: fact_a_stock_intraday_bar_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.fact_a_stock_intraday_bar_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: fact_a_stock_intraday_bar_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.fact_a_stock_intraday_bar_id_seq OWNED BY public.fact_a_stock_intraday_bar.id;


--
-- Name: fact_a_stock_quote; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_a_stock_quote (
    symbol character varying(24) NOT NULL,
    open numeric(24,8),
    high numeric(24,8),
    low numeric(24,8),
    previous_close numeric(24,8),
    volume_unit character varying(12) NOT NULL,
    as_of character varying(40),
    price numeric(24,8) NOT NULL,
    change numeric(24,8) NOT NULL,
    change_percent numeric(16,8) NOT NULL,
    volume numeric(28,4) NOT NULL,
    turnover numeric(28,4) NOT NULL,
    provider character varying(80) NOT NULL,
    source_api character varying(80) NOT NULL,
    fetched_at timestamp with time zone NOT NULL
);


--
-- Name: TABLE fact_a_stock_quote; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.fact_a_stock_quote IS 'A 股最新报价事实表，每只股票保留最新成功采集的一条记录。';


--
-- Name: COLUMN fact_a_stock_quote.symbol; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_quote.symbol IS '关联 A 股维度。';


--
-- Name: COLUMN fact_a_stock_quote.open; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_quote.open IS '当日开盘价。';


--
-- Name: COLUMN fact_a_stock_quote.high; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_quote.high IS '当日最高价。';


--
-- Name: COLUMN fact_a_stock_quote.low; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_quote.low IS '当日最低价。';


--
-- Name: COLUMN fact_a_stock_quote.previous_close; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_quote.previous_close IS '前一交易日收盘价。';


--
-- Name: COLUMN fact_a_stock_quote.volume_unit; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_quote.volume_unit IS '成交量单位。';


--
-- Name: COLUMN fact_a_stock_quote.as_of; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_quote.as_of IS '数据源提供的行情时间。';


--
-- Name: COLUMN fact_a_stock_quote.price; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_quote.price IS '最新成交价或指数点位。';


--
-- Name: COLUMN fact_a_stock_quote.change; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_quote.change IS '相对前收盘的变动值。';


--
-- Name: COLUMN fact_a_stock_quote.change_percent; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_quote.change_percent IS '相对前收盘的涨跌幅百分比。';


--
-- Name: COLUMN fact_a_stock_quote.volume; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_quote.volume IS '当日成交量。';


--
-- Name: COLUMN fact_a_stock_quote.turnover; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_quote.turnover IS '当日成交额。';


--
-- Name: COLUMN fact_a_stock_quote.provider; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_quote.provider IS '行情数据提供方。';


--
-- Name: COLUMN fact_a_stock_quote.source_api; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_quote.source_api IS '行情来源接口标识。';


--
-- Name: COLUMN fact_a_stock_quote.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_a_stock_quote.fetched_at IS '本系统采集时间。';


--
-- Name: fact_dividend_event; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_dividend_event (
    event_id bigint NOT NULL,
    instrument_id bigint NOT NULL,
    event_hash character varying(64) NOT NULL,
    report_period date,
    announced_on date,
    ex_date date,
    record_date date,
    payable_on date,
    distribution_type character varying(64),
    cash_dividend_per_share numeric(26,8),
    currency character varying(8),
    raw_description text,
    source_api character varying(100) NOT NULL,
    fetched_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: TABLE fact_dividend_event; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.fact_dividend_event IS '证券分红事件事实表，记录报告期、公告日、除息日、派息金额及来源描述。';


--
-- Name: COLUMN fact_dividend_event.event_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_dividend_event.event_id IS '分红事件记录主键。';


--
-- Name: COLUMN fact_dividend_event.instrument_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_dividend_event.instrument_id IS '关联统一证券维度的证券主键。';


--
-- Name: COLUMN fact_dividend_event.event_hash; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_dividend_event.event_hash IS '依据证券和分红事件信息生成的去重标识。';


--
-- Name: COLUMN fact_dividend_event.report_period; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_dividend_event.report_period IS '该分红方案所属的财务报告期。';


--
-- Name: COLUMN fact_dividend_event.announced_on; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_dividend_event.announced_on IS '分红方案公告日期。';


--
-- Name: COLUMN fact_dividend_event.ex_date; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_dividend_event.ex_date IS '除权除息日期。';


--
-- Name: COLUMN fact_dividend_event.record_date; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_dividend_event.record_date IS '股权登记日期。';


--
-- Name: COLUMN fact_dividend_event.payable_on; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_dividend_event.payable_on IS '股息预计或实际支付日期。';


--
-- Name: COLUMN fact_dividend_event.distribution_type; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_dividend_event.distribution_type IS '分红或派息方案类型。';


--
-- Name: COLUMN fact_dividend_event.cash_dividend_per_share; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_dividend_event.cash_dividend_per_share IS '每股现金股息金额。';


--
-- Name: COLUMN fact_dividend_event.currency; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_dividend_event.currency IS '每股现金股息使用的币种。';


--
-- Name: COLUMN fact_dividend_event.raw_description; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_dividend_event.raw_description IS '来源提供的原始分红方案描述。';


--
-- Name: COLUMN fact_dividend_event.source_api; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_dividend_event.source_api IS '分红事件数据来源接口标识。';


--
-- Name: COLUMN fact_dividend_event.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_dividend_event.fetched_at IS '本系统获取或更新分红事件的时间。';


--
-- Name: fact_dividend_event_event_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.fact_dividend_event_event_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: fact_dividend_event_event_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.fact_dividend_event_event_id_seq OWNED BY public.fact_dividend_event.event_id;


--
-- Name: fact_financial_metric; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_financial_metric (
    metric_value_id bigint NOT NULL,
    report_id bigint NOT NULL,
    metric_code character varying(64) NOT NULL,
    metric_value numeric(32,8) NOT NULL,
    reported_unit character varying(24) NOT NULL,
    reported_currency character varying(8),
    segment_code character varying(64) NOT NULL,
    segment_name character varying(120),
    source_label character varying(120),
    fetched_at timestamp with time zone NOT NULL
);


--
-- Name: TABLE fact_financial_metric; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.fact_financial_metric IS '财务指标事实表，以报告、指标代码和分部口径唯一保存财务数值。';


--
-- Name: COLUMN fact_financial_metric.metric_value_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_financial_metric.metric_value_id IS '财务指标数值记录主键。';


--
-- Name: COLUMN fact_financial_metric.report_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_financial_metric.report_id IS '关联财务报告元数据。';


--
-- Name: COLUMN fact_financial_metric.metric_code; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_financial_metric.metric_code IS '关联标准财务指标代码。';


--
-- Name: COLUMN fact_financial_metric.metric_value; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_financial_metric.metric_value IS '按来源口径记录的财务指标数值。';


--
-- Name: COLUMN fact_financial_metric.reported_unit; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_financial_metric.reported_unit IS '来源实际使用的数值单位。';


--
-- Name: COLUMN fact_financial_metric.reported_currency; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_financial_metric.reported_currency IS '该指标数值对应的币种。';


--
-- Name: COLUMN fact_financial_metric.segment_code; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_financial_metric.segment_code IS '业务分部代码；整体口径使用 consolidated。';


--
-- Name: COLUMN fact_financial_metric.segment_name; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_financial_metric.segment_name IS '来源披露的业务分部名称。';


--
-- Name: COLUMN fact_financial_metric.source_label; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_financial_metric.source_label IS '来源数据中的原始字段名称。';


--
-- Name: COLUMN fact_financial_metric.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_financial_metric.fetched_at IS '本系统获取或更新该指标数值的时间。';


--
-- Name: fact_financial_metric_metric_value_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.fact_financial_metric_metric_value_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: fact_financial_metric_metric_value_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.fact_financial_metric_metric_value_id_seq OWNED BY public.fact_financial_metric.metric_value_id;


--
-- Name: fact_financial_report; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_financial_report (
    report_id bigint NOT NULL,
    instrument_id bigint NOT NULL,
    report_period date NOT NULL,
    report_type character varying(24) NOT NULL,
    statement_scope character varying(16) NOT NULL,
    disclosure_date date,
    currency character varying(8),
    revision_no integer NOT NULL,
    source character varying(80) NOT NULL,
    source_report_id character varying(120),
    source_url text,
    fetched_at timestamp with time zone NOT NULL
);


--
-- Name: TABLE fact_financial_report; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.fact_financial_report IS '财务报告事实表，保存报告期、披露信息、币种和可追溯来源。';


--
-- Name: COLUMN fact_financial_report.report_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_financial_report.report_id IS '财务报告记录主键。';


--
-- Name: COLUMN fact_financial_report.instrument_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_financial_report.instrument_id IS '关联统一证券维度。';


--
-- Name: COLUMN fact_financial_report.report_period; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_financial_report.report_period IS '财务数据所属报告期截止日期。';


--
-- Name: COLUMN fact_financial_report.report_type; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_financial_report.report_type IS '报告类型，例如年报、中报或季度报告。';


--
-- Name: COLUMN fact_financial_report.statement_scope; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_financial_report.statement_scope IS '报表口径，例如合并报表或母公司报表。';


--
-- Name: COLUMN fact_financial_report.disclosure_date; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_financial_report.disclosure_date IS '公司正式披露报告的日期。';


--
-- Name: COLUMN fact_financial_report.currency; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_financial_report.currency IS '报告主要币种；未知或不适用时为空。';


--
-- Name: COLUMN fact_financial_report.revision_no; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_financial_report.revision_no IS '同一报告期的修订版本序号。';


--
-- Name: COLUMN fact_financial_report.source; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_financial_report.source IS '报告元数据来源。';


--
-- Name: COLUMN fact_financial_report.source_report_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_financial_report.source_report_id IS '来源系统中的报告或公告标识。';


--
-- Name: COLUMN fact_financial_report.source_url; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_financial_report.source_url IS '可追溯到原始报告或公告的链接。';


--
-- Name: COLUMN fact_financial_report.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_financial_report.fetched_at IS '本系统获取报告元数据的时间。';


--
-- Name: fact_financial_report_report_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.fact_financial_report_report_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: fact_financial_report_report_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.fact_financial_report_report_id_seq OWNED BY public.fact_financial_report.report_id;


--
-- Name: fact_fuyao_observation; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_fuyao_observation (
    capability character varying(24) NOT NULL,
    symbol character varying(32) NOT NULL,
    observed_at timestamp with time zone,
    fetched_at timestamp with time zone NOT NULL,
    payload jsonb NOT NULL
);


--
-- Name: fact_hk_index_daily_bar; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_hk_index_daily_bar (
    volume numeric(28,4),
    symbol character varying(24) NOT NULL,
    id integer NOT NULL,
    trade_date date NOT NULL,
    open numeric(24,8) NOT NULL,
    high numeric(24,8) NOT NULL,
    low numeric(24,8) NOT NULL,
    close numeric(24,8) NOT NULL,
    turnover numeric(28,4) NOT NULL,
    currency character varying(8) NOT NULL,
    provider character varying(80) NOT NULL,
    source_api character varying(80) NOT NULL,
    fetched_at timestamp with time zone NOT NULL
);


--
-- Name: TABLE fact_hk_index_daily_bar; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.fact_hk_index_daily_bar IS '中国香港指数日 K 事实表，以指数和交易日保证唯一。';


--
-- Name: COLUMN fact_hk_index_daily_bar.symbol; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_daily_bar.symbol IS '关联香港指数维度。';


--
-- Name: COLUMN fact_hk_index_daily_bar.id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_daily_bar.id IS '指数日 K 事实记录主键。';


--
-- Name: COLUMN fact_hk_index_daily_bar.trade_date; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_daily_bar.trade_date IS '交易日期。';


--
-- Name: COLUMN fact_hk_index_daily_bar.open; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_daily_bar.open IS '开盘点位。';


--
-- Name: COLUMN fact_hk_index_daily_bar.high; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_daily_bar.high IS '最高点位。';


--
-- Name: COLUMN fact_hk_index_daily_bar.low; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_daily_bar.low IS '最低点位。';


--
-- Name: COLUMN fact_hk_index_daily_bar.close; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_daily_bar.close IS '收盘点位。';


--
-- Name: COLUMN fact_hk_index_daily_bar.turnover; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_daily_bar.turnover IS '成交额。';


--
-- Name: COLUMN fact_hk_index_daily_bar.currency; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_daily_bar.currency IS '数据源提供的币种或指数单位。';


--
-- Name: COLUMN fact_hk_index_daily_bar.provider; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_daily_bar.provider IS '行情数据提供方。';


--
-- Name: COLUMN fact_hk_index_daily_bar.source_api; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_daily_bar.source_api IS '行情来源接口标识。';


--
-- Name: COLUMN fact_hk_index_daily_bar.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_daily_bar.fetched_at IS '本系统采集或更新该行的时间。';


--
-- Name: fact_hk_index_daily_bar_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.fact_hk_index_daily_bar_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: fact_hk_index_daily_bar_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.fact_hk_index_daily_bar_id_seq OWNED BY public.fact_hk_index_daily_bar.id;


--
-- Name: fact_hk_index_intraday_bar; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_hk_index_intraday_bar (
    high numeric(24,8),
    low numeric(24,8),
    volume numeric(28,4),
    turnover numeric(28,4),
    symbol character varying(24) NOT NULL,
    id integer NOT NULL,
    trade_date date NOT NULL,
    bar_time timestamp with time zone NOT NULL,
    open numeric(24,8),
    close numeric(24,8) NOT NULL,
    average numeric(24,8),
    currency character varying(8) NOT NULL,
    volume_unit character varying(12) NOT NULL,
    provider character varying(80) NOT NULL,
    source_api character varying(80) NOT NULL,
    fetched_at timestamp with time zone NOT NULL
);


--
-- Name: TABLE fact_hk_index_intraday_bar; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.fact_hk_index_intraday_bar IS '中国香港指数分钟行情事实表，按指数和分钟时间去重。';


--
-- Name: COLUMN fact_hk_index_intraday_bar.symbol; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_intraday_bar.symbol IS '关联香港指数维度。';


--
-- Name: COLUMN fact_hk_index_intraday_bar.id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_intraday_bar.id IS '分钟事实记录主键。';


--
-- Name: COLUMN fact_hk_index_intraday_bar.trade_date; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_intraday_bar.trade_date IS '交易日期。';


--
-- Name: COLUMN fact_hk_index_intraday_bar.bar_time; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_intraday_bar.bar_time IS '分钟行情时间戳。';


--
-- Name: COLUMN fact_hk_index_intraday_bar.open; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_intraday_bar.open IS '分钟开盘价或点位。';


--
-- Name: COLUMN fact_hk_index_intraday_bar.close; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_intraday_bar.close IS '分钟收盘价或点位。';


--
-- Name: COLUMN fact_hk_index_intraday_bar.average; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_intraday_bar.average IS '来源提供的分钟均价。';


--
-- Name: COLUMN fact_hk_index_intraday_bar.currency; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_intraday_bar.currency IS '币种或指数单位。';


--
-- Name: COLUMN fact_hk_index_intraday_bar.volume_unit; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_intraday_bar.volume_unit IS '成交量单位。';


--
-- Name: COLUMN fact_hk_index_intraday_bar.provider; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_intraday_bar.provider IS '行情数据提供方。';


--
-- Name: COLUMN fact_hk_index_intraday_bar.source_api; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_intraday_bar.source_api IS '行情来源接口标识。';


--
-- Name: COLUMN fact_hk_index_intraday_bar.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_intraday_bar.fetched_at IS '本系统采集或更新该行的时间。';


--
-- Name: fact_hk_index_intraday_bar_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.fact_hk_index_intraday_bar_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: fact_hk_index_intraday_bar_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.fact_hk_index_intraday_bar_id_seq OWNED BY public.fact_hk_index_intraday_bar.id;


--
-- Name: fact_hk_index_quote; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_hk_index_quote (
    symbol character varying(24) NOT NULL,
    as_of character varying(40),
    price numeric(24,8) NOT NULL,
    change numeric(24,8) NOT NULL,
    change_percent numeric(16,8) NOT NULL,
    volume numeric(28,4) NOT NULL,
    turnover numeric(28,4) NOT NULL,
    provider character varying(80) NOT NULL,
    source_api character varying(80) NOT NULL,
    fetched_at timestamp with time zone NOT NULL
);


--
-- Name: TABLE fact_hk_index_quote; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.fact_hk_index_quote IS '中国香港指数最新报价事实表，每只指数保留最新成功采集的一条记录。';


--
-- Name: COLUMN fact_hk_index_quote.symbol; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_quote.symbol IS '关联香港指数维度。';


--
-- Name: COLUMN fact_hk_index_quote.as_of; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_quote.as_of IS '数据源提供的行情时间。';


--
-- Name: COLUMN fact_hk_index_quote.price; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_quote.price IS '最新成交价或指数点位。';


--
-- Name: COLUMN fact_hk_index_quote.change; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_quote.change IS '相对前收盘的变动值。';


--
-- Name: COLUMN fact_hk_index_quote.change_percent; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_quote.change_percent IS '相对前收盘的涨跌幅百分比。';


--
-- Name: COLUMN fact_hk_index_quote.volume; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_quote.volume IS '当日成交量。';


--
-- Name: COLUMN fact_hk_index_quote.turnover; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_quote.turnover IS '当日成交额。';


--
-- Name: COLUMN fact_hk_index_quote.provider; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_quote.provider IS '行情数据提供方。';


--
-- Name: COLUMN fact_hk_index_quote.source_api; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_quote.source_api IS '行情来源接口标识。';


--
-- Name: COLUMN fact_hk_index_quote.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_index_quote.fetched_at IS '本系统采集时间。';


--
-- Name: fact_hk_stock_daily_bar; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_hk_stock_daily_bar (
    turnover numeric(28,4),
    symbol character varying(24) NOT NULL,
    id integer NOT NULL,
    trade_date date NOT NULL,
    adjust_mode character varying(8) NOT NULL,
    open numeric(24,8) NOT NULL,
    high numeric(24,8) NOT NULL,
    low numeric(24,8) NOT NULL,
    close numeric(24,8) NOT NULL,
    volume numeric(28,4) NOT NULL,
    currency character varying(8) NOT NULL,
    volume_unit character varying(12) NOT NULL,
    provider character varying(80) NOT NULL,
    source_api character varying(80) NOT NULL,
    fetched_at timestamp with time zone NOT NULL
);


--
-- Name: TABLE fact_hk_stock_daily_bar; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.fact_hk_stock_daily_bar IS '港股日 K 事实表，以股票、交易日和复权口径保证唯一。';


--
-- Name: COLUMN fact_hk_stock_daily_bar.symbol; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_daily_bar.symbol IS '关联港股维度。';


--
-- Name: COLUMN fact_hk_stock_daily_bar.id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_daily_bar.id IS '日 K 事实记录主键。';


--
-- Name: COLUMN fact_hk_stock_daily_bar.trade_date; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_daily_bar.trade_date IS '交易日期。';


--
-- Name: COLUMN fact_hk_stock_daily_bar.adjust_mode; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_daily_bar.adjust_mode IS '价格复权方式。';


--
-- Name: COLUMN fact_hk_stock_daily_bar.open; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_daily_bar.open IS '开盘价。';


--
-- Name: COLUMN fact_hk_stock_daily_bar.high; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_daily_bar.high IS '最高价。';


--
-- Name: COLUMN fact_hk_stock_daily_bar.low; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_daily_bar.low IS '最低价。';


--
-- Name: COLUMN fact_hk_stock_daily_bar.close; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_daily_bar.close IS '收盘价。';


--
-- Name: COLUMN fact_hk_stock_daily_bar.volume; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_daily_bar.volume IS '成交量。';


--
-- Name: COLUMN fact_hk_stock_daily_bar.currency; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_daily_bar.currency IS '价格和成交额币种。';


--
-- Name: COLUMN fact_hk_stock_daily_bar.volume_unit; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_daily_bar.volume_unit IS '成交量单位。';


--
-- Name: COLUMN fact_hk_stock_daily_bar.provider; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_daily_bar.provider IS '行情数据提供方。';


--
-- Name: COLUMN fact_hk_stock_daily_bar.source_api; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_daily_bar.source_api IS '行情来源接口标识。';


--
-- Name: COLUMN fact_hk_stock_daily_bar.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_daily_bar.fetched_at IS '本系统采集或更新该行的时间。';


--
-- Name: fact_hk_stock_daily_bar_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.fact_hk_stock_daily_bar_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: fact_hk_stock_daily_bar_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.fact_hk_stock_daily_bar_id_seq OWNED BY public.fact_hk_stock_daily_bar.id;


--
-- Name: fact_hk_stock_intraday_bar; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_hk_stock_intraday_bar (
    high numeric(24,8),
    low numeric(24,8),
    volume numeric(28,4),
    turnover numeric(28,4),
    symbol character varying(24) NOT NULL,
    id integer NOT NULL,
    trade_date date NOT NULL,
    bar_time timestamp with time zone NOT NULL,
    open numeric(24,8),
    close numeric(24,8) NOT NULL,
    average numeric(24,8),
    currency character varying(8) NOT NULL,
    volume_unit character varying(12) NOT NULL,
    provider character varying(80) NOT NULL,
    source_api character varying(80) NOT NULL,
    fetched_at timestamp with time zone NOT NULL
);


--
-- Name: TABLE fact_hk_stock_intraday_bar; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.fact_hk_stock_intraday_bar IS '港股分钟行情事实表，按股票和分钟时间去重。';


--
-- Name: COLUMN fact_hk_stock_intraday_bar.symbol; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_intraday_bar.symbol IS '关联港股维度。';


--
-- Name: COLUMN fact_hk_stock_intraday_bar.id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_intraday_bar.id IS '分钟事实记录主键。';


--
-- Name: COLUMN fact_hk_stock_intraday_bar.trade_date; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_intraday_bar.trade_date IS '交易日期。';


--
-- Name: COLUMN fact_hk_stock_intraday_bar.bar_time; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_intraday_bar.bar_time IS '分钟行情时间戳。';


--
-- Name: COLUMN fact_hk_stock_intraday_bar.open; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_intraday_bar.open IS '分钟开盘价或点位。';


--
-- Name: COLUMN fact_hk_stock_intraday_bar.close; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_intraday_bar.close IS '分钟收盘价或点位。';


--
-- Name: COLUMN fact_hk_stock_intraday_bar.average; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_intraday_bar.average IS '来源提供的分钟均价。';


--
-- Name: COLUMN fact_hk_stock_intraday_bar.currency; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_intraday_bar.currency IS '币种或指数单位。';


--
-- Name: COLUMN fact_hk_stock_intraday_bar.volume_unit; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_intraday_bar.volume_unit IS '成交量单位。';


--
-- Name: COLUMN fact_hk_stock_intraday_bar.provider; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_intraday_bar.provider IS '行情数据提供方。';


--
-- Name: COLUMN fact_hk_stock_intraday_bar.source_api; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_intraday_bar.source_api IS '行情来源接口标识。';


--
-- Name: COLUMN fact_hk_stock_intraday_bar.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_intraday_bar.fetched_at IS '本系统采集或更新该行的时间。';


--
-- Name: fact_hk_stock_intraday_bar_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.fact_hk_stock_intraday_bar_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: fact_hk_stock_intraday_bar_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.fact_hk_stock_intraday_bar_id_seq OWNED BY public.fact_hk_stock_intraday_bar.id;


--
-- Name: fact_hk_stock_quote; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_hk_stock_quote (
    symbol character varying(24) NOT NULL,
    open numeric(24,8),
    high numeric(24,8),
    low numeric(24,8),
    previous_close numeric(24,8),
    volume_unit character varying(12) NOT NULL,
    as_of character varying(40),
    price numeric(24,8) NOT NULL,
    change numeric(24,8) NOT NULL,
    change_percent numeric(16,8) NOT NULL,
    volume numeric(28,4) NOT NULL,
    turnover numeric(28,4) NOT NULL,
    provider character varying(80) NOT NULL,
    source_api character varying(80) NOT NULL,
    fetched_at timestamp with time zone NOT NULL
);


--
-- Name: TABLE fact_hk_stock_quote; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.fact_hk_stock_quote IS '港股最新报价事实表，每只股票保留最新成功采集的一条记录。';


--
-- Name: COLUMN fact_hk_stock_quote.symbol; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_quote.symbol IS '关联港股维度。';


--
-- Name: COLUMN fact_hk_stock_quote.open; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_quote.open IS '当日开盘价。';


--
-- Name: COLUMN fact_hk_stock_quote.high; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_quote.high IS '当日最高价。';


--
-- Name: COLUMN fact_hk_stock_quote.low; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_quote.low IS '当日最低价。';


--
-- Name: COLUMN fact_hk_stock_quote.previous_close; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_quote.previous_close IS '前一交易日收盘价。';


--
-- Name: COLUMN fact_hk_stock_quote.volume_unit; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_quote.volume_unit IS '成交量单位。';


--
-- Name: COLUMN fact_hk_stock_quote.as_of; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_quote.as_of IS '数据源提供的行情时间。';


--
-- Name: COLUMN fact_hk_stock_quote.price; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_quote.price IS '最新成交价或指数点位。';


--
-- Name: COLUMN fact_hk_stock_quote.change; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_quote.change IS '相对前收盘的变动值。';


--
-- Name: COLUMN fact_hk_stock_quote.change_percent; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_quote.change_percent IS '相对前收盘的涨跌幅百分比。';


--
-- Name: COLUMN fact_hk_stock_quote.volume; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_quote.volume IS '当日成交量。';


--
-- Name: COLUMN fact_hk_stock_quote.turnover; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_quote.turnover IS '当日成交额。';


--
-- Name: COLUMN fact_hk_stock_quote.provider; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_quote.provider IS '行情数据提供方。';


--
-- Name: COLUMN fact_hk_stock_quote.source_api; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_quote.source_api IS '行情来源接口标识。';


--
-- Name: COLUMN fact_hk_stock_quote.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_hk_stock_quote.fetched_at IS '本系统采集时间。';


--
-- Name: fact_index_breadth_daily; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_index_breadth_daily (
    index_symbol character varying(32) NOT NULL,
    trade_date date NOT NULL,
    payload json NOT NULL,
    computed_at timestamp with time zone NOT NULL
);


--
-- Name: TABLE fact_index_breadth_daily; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.fact_index_breadth_daily IS '指数市场广度日汇总表，保存指数在交易日对应的市场广度计算结果。';


--
-- Name: COLUMN fact_index_breadth_daily.index_symbol; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_index_breadth_daily.index_symbol IS '市场广度统计所对应的指数代码。';


--
-- Name: COLUMN fact_index_breadth_daily.trade_date; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_index_breadth_daily.trade_date IS '市场广度指标对应的交易日期。';


--
-- Name: COLUMN fact_index_breadth_daily.payload; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_index_breadth_daily.payload IS '该交易日的市场广度指标集合，以 JSON 格式保存。';


--
-- Name: COLUMN fact_index_breadth_daily.computed_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_index_breadth_daily.computed_at IS '本系统计算该市场广度结果的时间。';


--
-- Name: fact_industry_daily; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_industry_daily (
    industry_id bigint NOT NULL,
    trade_date date NOT NULL,
    payload json NOT NULL,
    computed_at timestamp with time zone NOT NULL,
    currency character varying(8),
    volume_unit character varying(24),
    market_cap numeric(32,8),
    dividend_yield_percent numeric(16,8),
    change_percent numeric(16,8),
    volume numeric(32,4),
    turnover numeric(32,4),
    member_count integer,
    matched_stock_count integer,
    industry_count integer,
    performance_1w_percent numeric(16,8),
    performance_1m_percent numeric(16,8),
    performance_3m_percent numeric(16,8),
    performance_6m_percent numeric(16,8),
    performance_ytd_percent numeric(16,8),
    performance_1y_percent numeric(16,8),
    performance_5y_percent numeric(16,8),
    performance_10y_percent numeric(16,8),
    performance_all_percent numeric(16,8),
    data_as_of timestamp with time zone,
    source_api text,
    calculation_method text,
    session_code character varying(8) DEFAULT 'PM'::character varying NOT NULL,
    CONSTRAINT ck_fact_industry_daily_industry_count CHECK (((industry_count IS NULL) OR (industry_count >= 0))),
    CONSTRAINT ck_fact_industry_daily_matched_count CHECK (((matched_stock_count IS NULL) OR (matched_stock_count >= 0))),
    CONSTRAINT ck_fact_industry_daily_member_count CHECK (((member_count IS NULL) OR (member_count >= 0))),
    CONSTRAINT ck_fact_industry_daily_session_code CHECK (((session_code)::text = ANY ((ARRAY['AM'::character varying, 'PM'::character varying])::text[])))
);


--
-- Name: TABLE fact_industry_daily; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.fact_industry_daily IS '板块和行业每日统计事实表，保存分类节点的市值、表现、成交、成分数量及统计口径。';


--
-- Name: COLUMN fact_industry_daily.industry_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_industry_daily.industry_id IS '板块或行业分类节点主键。';


--
-- Name: COLUMN fact_industry_daily.trade_date; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_industry_daily.trade_date IS '分类节点统计数据对应的交易日期。';


--
-- Name: COLUMN fact_industry_daily.payload; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_industry_daily.payload IS '完整统计结果的 JSON 数据，用于保留扩展指标或兼容字段。';


--
-- Name: COLUMN fact_industry_daily.computed_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_industry_daily.computed_at IS '本系统计算或写入该分类统计结果的时间。';


--
-- Name: COLUMN fact_industry_daily.currency; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_industry_daily.currency IS '市值或成交金额使用的币种。';


--
-- Name: COLUMN fact_industry_daily.volume_unit; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_industry_daily.volume_unit IS '成交量使用的单位。';


--
-- Name: COLUMN fact_industry_daily.market_cap; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_industry_daily.market_cap IS '该板块或行业成分证券的总市值。';


--
-- Name: COLUMN fact_industry_daily.dividend_yield_percent; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_industry_daily.dividend_yield_percent IS '该板块或行业的股息率百分数值。';


--
-- Name: COLUMN fact_industry_daily.change_percent; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_industry_daily.change_percent IS '该板块或行业当日涨跌幅百分数值。';


--
-- Name: COLUMN fact_industry_daily.volume; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_industry_daily.volume IS '该板块或行业成分证券的合计成交量。';


--
-- Name: COLUMN fact_industry_daily.turnover; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_industry_daily.turnover IS '该板块或行业成分证券的合计成交金额。';


--
-- Name: COLUMN fact_industry_daily.member_count; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_industry_daily.member_count IS '来源统计的板块或行业成分证券数量。';


--
-- Name: COLUMN fact_industry_daily.matched_stock_count; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_industry_daily.matched_stock_count IS '成功匹配到本地证券维度的成分证券数量。';


--
-- Name: COLUMN fact_industry_daily.industry_count; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_industry_daily.industry_count IS '该板块下的行业数量；行业节点可为空。';


--
-- Name: COLUMN fact_industry_daily.performance_1w_percent; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_industry_daily.performance_1w_percent IS '一周区间表现百分数值。';


--
-- Name: COLUMN fact_industry_daily.performance_1m_percent; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_industry_daily.performance_1m_percent IS '一月区间表现百分数值。';


--
-- Name: COLUMN fact_industry_daily.performance_3m_percent; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_industry_daily.performance_3m_percent IS '三个月区间表现百分数值。';


--
-- Name: COLUMN fact_industry_daily.performance_6m_percent; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_industry_daily.performance_6m_percent IS '六个月区间表现百分数值。';


--
-- Name: COLUMN fact_industry_daily.performance_ytd_percent; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_industry_daily.performance_ytd_percent IS '本年年初至统计日的表现百分数值。';


--
-- Name: COLUMN fact_industry_daily.performance_1y_percent; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_industry_daily.performance_1y_percent IS '一年区间表现百分数值。';


--
-- Name: COLUMN fact_industry_daily.performance_5y_percent; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_industry_daily.performance_5y_percent IS '五年区间表现百分数值。';


--
-- Name: COLUMN fact_industry_daily.performance_10y_percent; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_industry_daily.performance_10y_percent IS '十年区间表现百分数值。';


--
-- Name: COLUMN fact_industry_daily.performance_all_percent; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_industry_daily.performance_all_percent IS '自可用历史起始日至统计日的表现百分数值。';


--
-- Name: COLUMN fact_industry_daily.data_as_of; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_industry_daily.data_as_of IS '来源统计数据对应的时间。';


--
-- Name: COLUMN fact_industry_daily.source_api; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_industry_daily.source_api IS '分类统计数据来源接口标识。';


--
-- Name: COLUMN fact_industry_daily.calculation_method; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_industry_daily.calculation_method IS '统计指标的计算口径说明。';


--
-- Name: COLUMN fact_industry_daily.session_code; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_industry_daily.session_code IS '统计快照所属交易时段：AM 为午盘，PM 为收盘。';


--
-- Name: fact_macro_observation; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_macro_observation (
    code character varying(48) NOT NULL,
    period_end date NOT NULL,
    period_label text NOT NULL,
    value numeric(28,8) NOT NULL,
    fetched_at timestamp with time zone NOT NULL
);


--
-- Name: TABLE fact_macro_observation; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.fact_macro_observation IS '宏观指标观测事实表，按指标和统计期保存宏观指标数值。';


--
-- Name: COLUMN fact_macro_observation.code; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_macro_observation.code IS '关联宏观指标维度的指标代码。';


--
-- Name: COLUMN fact_macro_observation.period_end; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_macro_observation.period_end IS '该观测值所属统计期的结束日期。';


--
-- Name: COLUMN fact_macro_observation.period_label; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_macro_observation.period_label IS '来源提供的统计期标签。';


--
-- Name: COLUMN fact_macro_observation.value; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_macro_observation.value IS '该统计期对应的宏观指标数值。';


--
-- Name: COLUMN fact_macro_observation.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_macro_observation.fetched_at IS '本系统获取该宏观指标观测值的时间。';


--
-- Name: fact_mainland_index_daily_bar; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_mainland_index_daily_bar (
    symbol character varying(24) NOT NULL,
    id integer NOT NULL,
    trade_date date NOT NULL,
    open numeric(24,8) NOT NULL,
    high numeric(24,8) NOT NULL,
    low numeric(24,8) NOT NULL,
    close numeric(24,8) NOT NULL,
    volume numeric(28,4) NOT NULL,
    turnover numeric(28,4) NOT NULL,
    currency character varying(8) NOT NULL,
    provider character varying(80) NOT NULL,
    source_api character varying(80) NOT NULL,
    fetched_at timestamp with time zone NOT NULL
);


--
-- Name: TABLE fact_mainland_index_daily_bar; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.fact_mainland_index_daily_bar IS '中国大陆指数日 K 事实表，以指数和交易日保证唯一。';


--
-- Name: COLUMN fact_mainland_index_daily_bar.symbol; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_daily_bar.symbol IS '关联大陆指数维度。';


--
-- Name: COLUMN fact_mainland_index_daily_bar.id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_daily_bar.id IS '指数日 K 事实记录主键。';


--
-- Name: COLUMN fact_mainland_index_daily_bar.trade_date; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_daily_bar.trade_date IS '交易日期。';


--
-- Name: COLUMN fact_mainland_index_daily_bar.open; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_daily_bar.open IS '开盘点位。';


--
-- Name: COLUMN fact_mainland_index_daily_bar.high; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_daily_bar.high IS '最高点位。';


--
-- Name: COLUMN fact_mainland_index_daily_bar.low; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_daily_bar.low IS '最低点位。';


--
-- Name: COLUMN fact_mainland_index_daily_bar.close; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_daily_bar.close IS '收盘点位。';


--
-- Name: COLUMN fact_mainland_index_daily_bar.volume; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_daily_bar.volume IS '成交量。';


--
-- Name: COLUMN fact_mainland_index_daily_bar.turnover; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_daily_bar.turnover IS '成交额。';


--
-- Name: COLUMN fact_mainland_index_daily_bar.currency; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_daily_bar.currency IS '数据源提供的币种或指数单位。';


--
-- Name: COLUMN fact_mainland_index_daily_bar.provider; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_daily_bar.provider IS '行情数据提供方。';


--
-- Name: COLUMN fact_mainland_index_daily_bar.source_api; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_daily_bar.source_api IS '行情来源接口标识。';


--
-- Name: COLUMN fact_mainland_index_daily_bar.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_daily_bar.fetched_at IS '本系统采集或更新该行的时间。';


--
-- Name: fact_mainland_index_daily_bar_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.fact_mainland_index_daily_bar_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: fact_mainland_index_daily_bar_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.fact_mainland_index_daily_bar_id_seq OWNED BY public.fact_mainland_index_daily_bar.id;


--
-- Name: fact_mainland_index_intraday_bar; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_mainland_index_intraday_bar (
    high numeric(24,8),
    low numeric(24,8),
    volume numeric(28,4),
    turnover numeric(28,4),
    symbol character varying(24) NOT NULL,
    id integer NOT NULL,
    trade_date date NOT NULL,
    bar_time timestamp with time zone NOT NULL,
    open numeric(24,8),
    close numeric(24,8) NOT NULL,
    average numeric(24,8),
    currency character varying(8) NOT NULL,
    volume_unit character varying(12) NOT NULL,
    provider character varying(80) NOT NULL,
    source_api character varying(80) NOT NULL,
    fetched_at timestamp with time zone NOT NULL
);


--
-- Name: TABLE fact_mainland_index_intraday_bar; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.fact_mainland_index_intraday_bar IS '中国大陆指数分钟行情事实表，按指数和分钟时间去重。';


--
-- Name: COLUMN fact_mainland_index_intraday_bar.symbol; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_intraday_bar.symbol IS '关联大陆指数维度。';


--
-- Name: COLUMN fact_mainland_index_intraday_bar.id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_intraday_bar.id IS '分钟事实记录主键。';


--
-- Name: COLUMN fact_mainland_index_intraday_bar.trade_date; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_intraday_bar.trade_date IS '交易日期。';


--
-- Name: COLUMN fact_mainland_index_intraday_bar.bar_time; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_intraday_bar.bar_time IS '分钟行情时间戳。';


--
-- Name: COLUMN fact_mainland_index_intraday_bar.open; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_intraday_bar.open IS '分钟开盘价或点位。';


--
-- Name: COLUMN fact_mainland_index_intraday_bar.close; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_intraday_bar.close IS '分钟收盘价或点位。';


--
-- Name: COLUMN fact_mainland_index_intraday_bar.average; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_intraday_bar.average IS '来源提供的分钟均价。';


--
-- Name: COLUMN fact_mainland_index_intraday_bar.currency; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_intraday_bar.currency IS '币种或指数单位。';


--
-- Name: COLUMN fact_mainland_index_intraday_bar.volume_unit; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_intraday_bar.volume_unit IS '成交量单位。';


--
-- Name: COLUMN fact_mainland_index_intraday_bar.provider; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_intraday_bar.provider IS '行情数据提供方。';


--
-- Name: COLUMN fact_mainland_index_intraday_bar.source_api; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_intraday_bar.source_api IS '行情来源接口标识。';


--
-- Name: COLUMN fact_mainland_index_intraday_bar.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_intraday_bar.fetched_at IS '本系统采集或更新该行的时间。';


--
-- Name: fact_mainland_index_intraday_bar_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.fact_mainland_index_intraday_bar_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: fact_mainland_index_intraday_bar_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.fact_mainland_index_intraday_bar_id_seq OWNED BY public.fact_mainland_index_intraday_bar.id;


--
-- Name: fact_mainland_index_quote; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_mainland_index_quote (
    symbol character varying(24) NOT NULL,
    as_of character varying(40),
    price numeric(24,8) NOT NULL,
    change numeric(24,8) NOT NULL,
    change_percent numeric(16,8) NOT NULL,
    volume numeric(28,4) NOT NULL,
    turnover numeric(28,4) NOT NULL,
    provider character varying(80) NOT NULL,
    source_api character varying(80) NOT NULL,
    fetched_at timestamp with time zone NOT NULL
);


--
-- Name: TABLE fact_mainland_index_quote; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.fact_mainland_index_quote IS '中国大陆指数最新报价事实表，每只指数保留最新成功采集的一条记录。';


--
-- Name: COLUMN fact_mainland_index_quote.symbol; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_quote.symbol IS '关联大陆指数维度。';


--
-- Name: COLUMN fact_mainland_index_quote.as_of; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_quote.as_of IS '数据源提供的行情时间。';


--
-- Name: COLUMN fact_mainland_index_quote.price; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_quote.price IS '最新成交价或指数点位。';


--
-- Name: COLUMN fact_mainland_index_quote.change; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_quote.change IS '相对前收盘的变动值。';


--
-- Name: COLUMN fact_mainland_index_quote.change_percent; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_quote.change_percent IS '相对前收盘的涨跌幅百分比。';


--
-- Name: COLUMN fact_mainland_index_quote.volume; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_quote.volume IS '当日成交量。';


--
-- Name: COLUMN fact_mainland_index_quote.turnover; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_quote.turnover IS '当日成交额。';


--
-- Name: COLUMN fact_mainland_index_quote.provider; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_quote.provider IS '行情数据提供方。';


--
-- Name: COLUMN fact_mainland_index_quote.source_api; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_quote.source_api IS '行情来源接口标识。';


--
-- Name: COLUMN fact_mainland_index_quote.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_mainland_index_quote.fetched_at IS '本系统采集时间。';


--
-- Name: fact_market_delayed_snapshot; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_market_delayed_snapshot (
    batch_id bigint NOT NULL,
    market character varying(8) NOT NULL,
    trade_date date NOT NULL,
    started_at timestamp with time zone NOT NULL,
    finished_at timestamp with time zone NOT NULL,
    publish_at timestamp with time zone NOT NULL,
    source_min_at timestamp with time zone NOT NULL,
    source_max_at timestamp with time zone NOT NULL,
    universe_count integer NOT NULL,
    requested_count integer NOT NULL,
    row_count integer NOT NULL,
    payload jsonb NOT NULL,
    CONSTRAINT fact_market_delayed_snapshot_check CHECK (((finished_at >= started_at) AND (publish_at >= (finished_at + '00:15:00'::interval)) AND (source_max_at <= finished_at) AND (source_min_at <= source_max_at))),
    CONSTRAINT fact_market_delayed_snapshot_check1 CHECK (((universe_count >= requested_count) AND (requested_count >= row_count) AND (row_count > 0))),
    CONSTRAINT fact_market_delayed_snapshot_market_check CHECK (((market)::text = ANY ((ARRAY['CN'::character varying, 'HKEX'::character varying])::text[])))
);


--
-- Name: fact_market_delayed_snapshot_batch_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.fact_market_delayed_snapshot_batch_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: fact_market_delayed_snapshot_batch_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.fact_market_delayed_snapshot_batch_id_seq OWNED BY public.fact_market_delayed_snapshot.batch_id;


--
-- Name: fact_news_article; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_news_article (
    article_id bigint NOT NULL,
    source_id bigint NOT NULL,
    dedupe_key character varying(64) NOT NULL,
    external_id character varying(160),
    title character varying(500) NOT NULL,
    summary text,
    canonical_url text NOT NULL,
    published_at timestamp with time zone,
    fetched_at timestamp with time zone NOT NULL,
    language character varying(16),
    content_hash character varying(64)
);


--
-- Name: TABLE fact_news_article; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.fact_news_article IS '新闻文章事实表，仅保存新闻元数据和摘要，不代替新闻源发布全文。';


--
-- Name: COLUMN fact_news_article.article_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_news_article.article_id IS '新闻文章记录主键。';


--
-- Name: COLUMN fact_news_article.source_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_news_article.source_id IS '关联新闻来源。';


--
-- Name: COLUMN fact_news_article.dedupe_key; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_news_article.dedupe_key IS '来源范围内基于原文标识或链接生成的去重键。';


--
-- Name: COLUMN fact_news_article.external_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_news_article.external_id IS '新闻源提供的原始文章标识。';


--
-- Name: COLUMN fact_news_article.title; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_news_article.title IS '新闻标题。';


--
-- Name: COLUMN fact_news_article.summary; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_news_article.summary IS '新闻源提供的摘要或简短导语。';


--
-- Name: COLUMN fact_news_article.canonical_url; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_news_article.canonical_url IS '原新闻页面的规范链接。';


--
-- Name: COLUMN fact_news_article.published_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_news_article.published_at IS '新闻源披露的发布时间。';


--
-- Name: COLUMN fact_news_article.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_news_article.fetched_at IS '本系统抓取该新闻的时间。';


--
-- Name: COLUMN fact_news_article.language; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_news_article.language IS '文章语言代码，例如 zh-CN 或 en。';


--
-- Name: COLUMN fact_news_article.content_hash; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_news_article.content_hash IS '标题与摘要规范化后生成的内容校验值。';


--
-- Name: fact_news_article_article_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.fact_news_article_article_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: fact_news_article_article_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.fact_news_article_article_id_seq OWNED BY public.fact_news_article.article_id;


--
-- Name: fact_news_sentiment; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_news_sentiment (
    sentiment_id bigint NOT NULL,
    article_id bigint NOT NULL,
    model_name character varying(100) NOT NULL,
    prompt_version character varying(40) NOT NULL,
    sentiment_label character varying(12) NOT NULL,
    confidence numeric(8,6),
    evidence text,
    analyzed_text_scope character varying(16) NOT NULL,
    analyzed_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_news_sentiment_confidence CHECK (((confidence IS NULL) OR ((confidence >= (0)::numeric) AND (confidence <= (1)::numeric)))),
    CONSTRAINT ck_news_sentiment_label CHECK (((sentiment_label)::text = ANY ((ARRAY['positive'::character varying, 'neutral'::character varying, 'negative'::character varying])::text[])))
);


--
-- Name: TABLE fact_news_sentiment; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.fact_news_sentiment IS '新闻情绪分析事实表，保存模型对新闻的情绪判断、置信度、证据和分析范围。';


--
-- Name: COLUMN fact_news_sentiment.sentiment_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_news_sentiment.sentiment_id IS '新闻情绪分析记录主键。';


--
-- Name: COLUMN fact_news_sentiment.article_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_news_sentiment.article_id IS '关联新闻文章事实表的文章主键。';


--
-- Name: COLUMN fact_news_sentiment.model_name; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_news_sentiment.model_name IS '执行情绪分析的模型名称或版本。';


--
-- Name: COLUMN fact_news_sentiment.prompt_version; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_news_sentiment.prompt_version IS '本次分析所用提示词版本。';


--
-- Name: COLUMN fact_news_sentiment.sentiment_label; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_news_sentiment.sentiment_label IS '情绪分类结果，例如 positive、neutral 或 negative。';


--
-- Name: COLUMN fact_news_sentiment.confidence; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_news_sentiment.confidence IS '模型对情绪分类结果的置信度，范围为 0 到 1。';


--
-- Name: COLUMN fact_news_sentiment.evidence; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_news_sentiment.evidence IS '支持情绪判断的原文证据或说明。';


--
-- Name: COLUMN fact_news_sentiment.analyzed_text_scope; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_news_sentiment.analyzed_text_scope IS '本次分析使用的文本范围，例如标题或摘要。';


--
-- Name: COLUMN fact_news_sentiment.analyzed_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_news_sentiment.analyzed_at IS '本系统完成新闻情绪分析的时间。';


--
-- Name: fact_news_sentiment_sentiment_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.fact_news_sentiment_sentiment_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: fact_news_sentiment_sentiment_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.fact_news_sentiment_sentiment_id_seq OWNED BY public.fact_news_sentiment.sentiment_id;


--
-- Name: fact_shareholder_holding; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_shareholder_holding (
    holding_id bigint NOT NULL,
    instrument_id bigint NOT NULL,
    report_date date NOT NULL,
    holder_name character varying(300) NOT NULL,
    shares numeric(32,4),
    holding_percent numeric(14,6),
    source_api character varying(100) NOT NULL,
    fetched_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: TABLE fact_shareholder_holding; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.fact_shareholder_holding IS '股东持仓事实表，按证券、报告日期、持有人和来源记录持股数量及比例。';


--
-- Name: COLUMN fact_shareholder_holding.holding_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_shareholder_holding.holding_id IS '股东持仓记录主键。';


--
-- Name: COLUMN fact_shareholder_holding.instrument_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_shareholder_holding.instrument_id IS '关联统一证券维度的证券主键。';


--
-- Name: COLUMN fact_shareholder_holding.report_date; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_shareholder_holding.report_date IS '该持仓记录对应的报告期或数据日期。';


--
-- Name: COLUMN fact_shareholder_holding.holder_name; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_shareholder_holding.holder_name IS '股东或持有人名称。';


--
-- Name: COLUMN fact_shareholder_holding.shares; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_shareholder_holding.shares IS '该股东持有的股份数量。';


--
-- Name: COLUMN fact_shareholder_holding.holding_percent; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_shareholder_holding.holding_percent IS '来源提供的持股比例。';


--
-- Name: COLUMN fact_shareholder_holding.source_api; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_shareholder_holding.source_api IS '股东持仓数据来源接口标识。';


--
-- Name: COLUMN fact_shareholder_holding.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_shareholder_holding.fetched_at IS '本系统获取或更新持仓记录的时间。';


--
-- Name: fact_shareholder_holding_holding_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.fact_shareholder_holding_holding_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: fact_shareholder_holding_holding_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.fact_shareholder_holding_holding_id_seq OWNED BY public.fact_shareholder_holding.holding_id;


--
-- Name: fact_technical_indicator; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_technical_indicator (
    result_id bigint NOT NULL,
    instrument_id bigint NOT NULL,
    as_of date NOT NULL,
    "interval" character varying(8) NOT NULL,
    adjust_mode character varying(8) NOT NULL,
    indicator_code character varying(40) NOT NULL,
    value numeric(26,10) NOT NULL,
    signal integer NOT NULL,
    calculation_version character varying(32) NOT NULL,
    calculated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_tech_indicator_signal CHECK ((signal = ANY (ARRAY['-1'::integer, 0, 1])))
);


--
-- Name: TABLE fact_technical_indicator; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.fact_technical_indicator IS '技术指标事实表，保存按证券、日期、周期和指标代码计算的指标值与信号。';


--
-- Name: COLUMN fact_technical_indicator.result_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_technical_indicator.result_id IS '技术指标计算结果主键。';


--
-- Name: COLUMN fact_technical_indicator.instrument_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_technical_indicator.instrument_id IS '关联统一证券维度的证券主键。';


--
-- Name: COLUMN fact_technical_indicator.as_of; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_technical_indicator.as_of IS '技术指标对应的计算日期。';


--
-- Name: COLUMN fact_technical_indicator."interval"; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_technical_indicator."interval" IS '技术指标计算周期，例如日线或周线。';


--
-- Name: COLUMN fact_technical_indicator.adjust_mode; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_technical_indicator.adjust_mode IS '计算所用行情的复权方式。';


--
-- Name: COLUMN fact_technical_indicator.indicator_code; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_technical_indicator.indicator_code IS '技术指标的稳定代码。';


--
-- Name: COLUMN fact_technical_indicator.value; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_technical_indicator.value IS '该技术指标计算得到的数值。';


--
-- Name: COLUMN fact_technical_indicator.signal; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_technical_indicator.signal IS '指标信号方向，-1、0、1 分别表示卖出、中性、买入。';


--
-- Name: COLUMN fact_technical_indicator.calculation_version; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_technical_indicator.calculation_version IS '指标计算逻辑的版本号。';


--
-- Name: COLUMN fact_technical_indicator.calculated_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_technical_indicator.calculated_at IS '本系统完成该指标计算的时间。';


--
-- Name: fact_technical_indicator_result_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.fact_technical_indicator_result_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: fact_technical_indicator_result_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.fact_technical_indicator_result_id_seq OWNED BY public.fact_technical_indicator.result_id;


--
-- Name: fact_technical_rating; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_technical_rating (
    rating_id bigint NOT NULL,
    instrument_id bigint NOT NULL,
    as_of date NOT NULL,
    "interval" character varying(8) NOT NULL,
    adjust_mode character varying(8) NOT NULL,
    oscillator_buy integer NOT NULL,
    oscillator_neutral integer NOT NULL,
    oscillator_sell integer NOT NULL,
    ma_buy integer NOT NULL,
    ma_neutral integer NOT NULL,
    ma_sell integer NOT NULL,
    overall_buy integer NOT NULL,
    overall_neutral integer NOT NULL,
    overall_sell integer NOT NULL,
    overall_score numeric(10,6) NOT NULL,
    calculation_version character varying(32) NOT NULL,
    calculated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: TABLE fact_technical_rating; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.fact_technical_rating IS '技术评级事实表，汇总振荡指标、移动平均线和综合信号的买入、中性及卖出数量。';


--
-- Name: COLUMN fact_technical_rating.rating_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_technical_rating.rating_id IS '技术评级汇总记录主键。';


--
-- Name: COLUMN fact_technical_rating.instrument_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_technical_rating.instrument_id IS '关联统一证券维度的证券主键。';


--
-- Name: COLUMN fact_technical_rating.as_of; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_technical_rating.as_of IS '技术评级对应的计算日期。';


--
-- Name: COLUMN fact_technical_rating."interval"; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_technical_rating."interval" IS '技术评级计算周期，例如日线或周线。';


--
-- Name: COLUMN fact_technical_rating.adjust_mode; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_technical_rating.adjust_mode IS '计算所用行情的复权方式。';


--
-- Name: COLUMN fact_technical_rating.oscillator_buy; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_technical_rating.oscillator_buy IS '振荡指标给出的买入信号数量。';


--
-- Name: COLUMN fact_technical_rating.oscillator_neutral; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_technical_rating.oscillator_neutral IS '振荡指标给出的中性信号数量。';


--
-- Name: COLUMN fact_technical_rating.oscillator_sell; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_technical_rating.oscillator_sell IS '振荡指标给出的卖出信号数量。';


--
-- Name: COLUMN fact_technical_rating.ma_buy; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_technical_rating.ma_buy IS '移动平均线指标给出的买入信号数量。';


--
-- Name: COLUMN fact_technical_rating.ma_neutral; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_technical_rating.ma_neutral IS '移动平均线指标给出的中性信号数量。';


--
-- Name: COLUMN fact_technical_rating.ma_sell; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_technical_rating.ma_sell IS '移动平均线指标给出的卖出信号数量。';


--
-- Name: COLUMN fact_technical_rating.overall_buy; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_technical_rating.overall_buy IS '综合技术指标给出的买入信号数量。';


--
-- Name: COLUMN fact_technical_rating.overall_neutral; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_technical_rating.overall_neutral IS '综合技术指标给出的中性信号数量。';


--
-- Name: COLUMN fact_technical_rating.overall_sell; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_technical_rating.overall_sell IS '综合技术指标给出的卖出信号数量。';


--
-- Name: COLUMN fact_technical_rating.overall_score; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_technical_rating.overall_score IS '综合技术信号的标准化评分。';


--
-- Name: COLUMN fact_technical_rating.calculation_version; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_technical_rating.calculation_version IS '技术评级计算逻辑的版本号。';


--
-- Name: COLUMN fact_technical_rating.calculated_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_technical_rating.calculated_at IS '本系统完成该评级计算的时间。';


--
-- Name: fact_technical_rating_rating_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.fact_technical_rating_rating_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: fact_technical_rating_rating_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.fact_technical_rating_rating_id_seq OWNED BY public.fact_technical_rating.rating_id;


--
-- Name: fact_valuation_daily; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_valuation_daily (
    valuation_id bigint NOT NULL,
    instrument_id bigint NOT NULL,
    trade_date date NOT NULL,
    market_cap numeric(32,4),
    float_market_cap numeric(32,4),
    pe_ttm numeric(20,8),
    pb numeric(20,8),
    ps_ttm numeric(20,8),
    dividend_yield_percent numeric(16,8),
    total_shares numeric(32,4),
    float_shares numeric(32,4),
    currency character varying(8) NOT NULL,
    source character varying(80) NOT NULL,
    source_api character varying(80) NOT NULL,
    fetched_at timestamp with time zone NOT NULL
);


--
-- Name: TABLE fact_valuation_daily; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.fact_valuation_daily IS '每日估值事实表，单独保存随市场价格变化的市值、PE、PB、PS 和股息率。';


--
-- Name: COLUMN fact_valuation_daily.valuation_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_valuation_daily.valuation_id IS '每日估值记录主键。';


--
-- Name: COLUMN fact_valuation_daily.instrument_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_valuation_daily.instrument_id IS '关联统一证券维度。';


--
-- Name: COLUMN fact_valuation_daily.trade_date; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_valuation_daily.trade_date IS '该估值记录对应的交易日期。';


--
-- Name: COLUMN fact_valuation_daily.market_cap; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_valuation_daily.market_cap IS '总市值，币种由 currency 指定。';


--
-- Name: COLUMN fact_valuation_daily.float_market_cap; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_valuation_daily.float_market_cap IS '流通市值，币种由 currency 指定。';


--
-- Name: COLUMN fact_valuation_daily.pe_ttm; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_valuation_daily.pe_ttm IS '市盈率 TTM。';


--
-- Name: COLUMN fact_valuation_daily.pb; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_valuation_daily.pb IS '市净率。';


--
-- Name: COLUMN fact_valuation_daily.ps_ttm; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_valuation_daily.ps_ttm IS '市销率 TTM。';


--
-- Name: COLUMN fact_valuation_daily.dividend_yield_percent; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_valuation_daily.dividend_yield_percent IS '股息收益率百分数值，例如 2.5 表示 2.5%。';


--
-- Name: COLUMN fact_valuation_daily.total_shares; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_valuation_daily.total_shares IS '总股本，单位为股。';


--
-- Name: COLUMN fact_valuation_daily.float_shares; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_valuation_daily.float_shares IS '流通股本，单位为股。';


--
-- Name: COLUMN fact_valuation_daily.currency; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_valuation_daily.currency IS '市值字段使用的币种代码。';


--
-- Name: COLUMN fact_valuation_daily.source; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_valuation_daily.source IS '估值数据来源。';


--
-- Name: COLUMN fact_valuation_daily.source_api; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_valuation_daily.source_api IS '估值数据使用的接口标识。';


--
-- Name: COLUMN fact_valuation_daily.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.fact_valuation_daily.fetched_at IS '本系统获取或更新估值数据的时间。';


--
-- Name: fact_valuation_daily_valuation_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.fact_valuation_daily_valuation_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: fact_valuation_daily_valuation_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.fact_valuation_daily_valuation_id_seq OWNED BY public.fact_valuation_daily.valuation_id;


--
-- Name: hist_instrument_industry; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.hist_instrument_industry (
    membership_history_id bigint NOT NULL,
    instrument_id bigint NOT NULL,
    scheme_code character varying(48) NOT NULL,
    industry_id bigint NOT NULL,
    valid_from date NOT NULL,
    valid_to date,
    observed_at timestamp with time zone DEFAULT now() NOT NULL,
    source_api text NOT NULL,
    source_record_id text,
    confidence numeric(6,5),
    is_primary boolean DEFAULT true NOT NULL,
    CONSTRAINT ck_hist_instrument_industry_confidence CHECK (((confidence IS NULL) OR ((confidence >= (0)::numeric) AND (confidence <= (1)::numeric)))),
    CONSTRAINT ck_hist_instrument_industry_valid_range CHECK (((valid_to IS NULL) OR (valid_to > valid_from)))
);


--
-- Name: TABLE hist_instrument_industry; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.hist_instrument_industry IS '证券行业归属历史表，保存来源提供的证券分类有效区间及本系统观察记录。';


--
-- Name: COLUMN hist_instrument_industry.membership_history_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.hist_instrument_industry.membership_history_id IS '证券行业归属历史记录主键。';


--
-- Name: COLUMN hist_instrument_industry.instrument_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.hist_instrument_industry.instrument_id IS '关联统一证券维度的证券主键。';


--
-- Name: COLUMN hist_instrument_industry.scheme_code; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.hist_instrument_industry.scheme_code IS '历史归属所使用的分类方案代码。';


--
-- Name: COLUMN hist_instrument_industry.industry_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.hist_instrument_industry.industry_id IS '历史时期证券所属的行业分类节点主键。';


--
-- Name: COLUMN hist_instrument_industry.valid_from; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.hist_instrument_industry.valid_from IS '来源明确提供的归属生效日期。';


--
-- Name: COLUMN hist_instrument_industry.valid_to; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.hist_instrument_industry.valid_to IS '来源明确提供的归属失效日期；当前仍有效时为空。';


--
-- Name: COLUMN hist_instrument_industry.observed_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.hist_instrument_industry.observed_at IS '本系统采集或观察到这条历史归属的时间。';


--
-- Name: COLUMN hist_instrument_industry.source_api; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.hist_instrument_industry.source_api IS '历史归属数据来源接口标识。';


--
-- Name: COLUMN hist_instrument_industry.source_record_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.hist_instrument_industry.source_record_id IS '来源系统中的证券或归属记录标识。';


--
-- Name: COLUMN hist_instrument_industry.confidence; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.hist_instrument_industry.confidence IS '来源或映射可信度，范围为 0 到 1。';


--
-- Name: COLUMN hist_instrument_industry.is_primary; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.hist_instrument_industry.is_primary IS '该历史归属是否为证券在此方案下的主要归属。';


--
-- Name: hist_instrument_industry_membership_history_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.hist_instrument_industry_membership_history_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: hist_instrument_industry_membership_history_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.hist_instrument_industry_membership_history_id_seq OWNED BY public.hist_instrument_industry.membership_history_id;


--
-- Name: market_breadth_snapshot; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.market_breadth_snapshot (
    market character varying(8) NOT NULL,
    payload jsonb NOT NULL,
    computed_at timestamp with time zone NOT NULL
);


--
-- Name: TABLE market_breadth_snapshot; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.market_breadth_snapshot IS '市场广度最新快照表，按市场保存最近一次成功计算的广度指标集合。';


--
-- Name: COLUMN market_breadth_snapshot.market; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.market_breadth_snapshot.market IS '该市场广度快照对应的市场代码。';


--
-- Name: COLUMN market_breadth_snapshot.payload; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.market_breadth_snapshot.payload IS '市场广度指标集合，以 JSON 格式保存。';


--
-- Name: COLUMN market_breadth_snapshot.computed_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.market_breadth_snapshot.computed_at IS '本系统最近一次成功计算该市场广度的时间。';


--
-- Name: market_community_trend; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.market_community_trend (
    market character varying(8) NOT NULL,
    symbol character varying(24) NOT NULL,
    "position" integer NOT NULL,
    name character varying(120) NOT NULL,
    logo_url character varying(500),
    fetched_at timestamp with time zone NOT NULL
);


--
-- Name: TABLE market_community_trend; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.market_community_trend IS '社区热度排名快照表，保存各市场的证券排名、名称、标识图片和采集时间。';


--
-- Name: COLUMN market_community_trend.market; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.market_community_trend.market IS '社区热度名单所属市场代码。';


--
-- Name: COLUMN market_community_trend.symbol; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.market_community_trend.symbol IS '社区热度名单中的证券系统代码。';


--
-- Name: COLUMN market_community_trend."position"; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.market_community_trend."position" IS '证券在该市场热度名单中的排名位置。';


--
-- Name: COLUMN market_community_trend.name; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.market_community_trend.name IS '来源提供的证券显示名称。';


--
-- Name: COLUMN market_community_trend.logo_url; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.market_community_trend.logo_url IS '证券标识图片的地址。';


--
-- Name: COLUMN market_community_trend.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.market_community_trend.fetched_at IS '本系统获取该市场热度名单的时间。';


--
-- Name: rel_index_constituent; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.rel_index_constituent (
    index_symbol character varying(32) NOT NULL,
    symbol character varying(32) NOT NULL,
    snapshot_date date NOT NULL,
    source_api text NOT NULL,
    effective_date date,
    fetched_at timestamp with time zone NOT NULL
);


--
-- Name: TABLE rel_index_constituent; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.rel_index_constituent IS '指数成分关系表，保存指数成分证券、成分快照日期和来源生效日期。';


--
-- Name: COLUMN rel_index_constituent.index_symbol; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_index_constituent.index_symbol IS '指数的系统代码。';


--
-- Name: COLUMN rel_index_constituent.symbol; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_index_constituent.symbol IS '指数成分证券的系统代码。';


--
-- Name: COLUMN rel_index_constituent.snapshot_date; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_index_constituent.snapshot_date IS '本次成分名单快照日期。';


--
-- Name: COLUMN rel_index_constituent.source_api; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_index_constituent.source_api IS '指数成分名单来源接口标识。';


--
-- Name: COLUMN rel_index_constituent.effective_date; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_index_constituent.effective_date IS '来源明确提供的成分名单生效日期。';


--
-- Name: COLUMN rel_index_constituent.fetched_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_index_constituent.fetched_at IS '本系统获取该成分名单记录的时间。';


--
-- Name: rel_industry_mapping; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.rel_industry_mapping (
    source_id bigint NOT NULL,
    target_id bigint NOT NULL,
    reviewed_at timestamp with time zone NOT NULL,
    mapping_status character varying(16) DEFAULT 'approved'::character varying NOT NULL,
    mapping_method text,
    confidence numeric(6,5),
    reviewed_by text,
    valid_from date,
    valid_to date,
    CONSTRAINT ck_rel_industry_mapping_confidence CHECK (((confidence IS NULL) OR ((confidence >= (0)::numeric) AND (confidence <= (1)::numeric)))),
    CONSTRAINT ck_rel_industry_mapping_status CHECK (((mapping_status)::text = ANY ((ARRAY['pending'::character varying, 'approved'::character varying, 'rejected'::character varying])::text[]))),
    CONSTRAINT ck_rel_industry_mapping_valid_range CHECK (((valid_to IS NULL) OR (valid_from IS NULL) OR (valid_to > valid_from)))
);


--
-- Name: TABLE rel_industry_mapping; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.rel_industry_mapping IS '分类节点映射关系表，保存不同分类方案之间经过审核的节点对应关系。';


--
-- Name: COLUMN rel_industry_mapping.source_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_industry_mapping.source_id IS '来源分类体系中的节点主键。';


--
-- Name: COLUMN rel_industry_mapping.target_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_industry_mapping.target_id IS '目标分类体系中的对应节点主键。';


--
-- Name: COLUMN rel_industry_mapping.reviewed_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_industry_mapping.reviewed_at IS '本次分类映射审核时间。';


--
-- Name: COLUMN rel_industry_mapping.mapping_status; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_industry_mapping.mapping_status IS '映射状态，例如待审核、已通过或已拒绝。';


--
-- Name: COLUMN rel_industry_mapping.mapping_method; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_industry_mapping.mapping_method IS '分类节点之间的映射方法或审核说明。';


--
-- Name: COLUMN rel_industry_mapping.confidence; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_industry_mapping.confidence IS '映射可信度，范围为 0 到 1。';


--
-- Name: COLUMN rel_industry_mapping.reviewed_by; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_industry_mapping.reviewed_by IS '执行审核的人员或审核流程标识。';


--
-- Name: COLUMN rel_industry_mapping.valid_from; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_industry_mapping.valid_from IS '该映射关系的生效日期。';


--
-- Name: COLUMN rel_industry_mapping.valid_to; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_industry_mapping.valid_to IS '该映射关系的失效日期。';


--
-- Name: rel_instrument_industry; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.rel_instrument_industry (
    instrument_id bigint NOT NULL,
    scheme_code character varying(48) NOT NULL,
    industry_id bigint NOT NULL,
    observed_at timestamp with time zone NOT NULL,
    source_api text NOT NULL,
    source_record_id text,
    confidence numeric(6,5),
    is_primary boolean DEFAULT true NOT NULL,
    valid_from date,
    valid_to date,
    CONSTRAINT ck_rel_instrument_industry_confidence CHECK (((confidence IS NULL) OR ((confidence >= (0)::numeric) AND (confidence <= (1)::numeric)))),
    CONSTRAINT ck_rel_instrument_industry_valid_range CHECK (((valid_to IS NULL) OR (valid_from IS NULL) OR (valid_to > valid_from)))
);


--
-- Name: TABLE rel_instrument_industry; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.rel_instrument_industry IS '证券行业当前归属关系表，记录证券在各分类方案下所属的行业节点。';


--
-- Name: COLUMN rel_instrument_industry.instrument_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_instrument_industry.instrument_id IS '关联统一证券维度的证券主键。';


--
-- Name: COLUMN rel_instrument_industry.scheme_code; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_instrument_industry.scheme_code IS '本条证券归属使用的分类方案代码。';


--
-- Name: COLUMN rel_instrument_industry.industry_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_instrument_industry.industry_id IS '证券当前所属的行业分类节点主键。';


--
-- Name: COLUMN rel_instrument_industry.observed_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_instrument_industry.observed_at IS '本系统观察到或更新该归属的时间。';


--
-- Name: COLUMN rel_instrument_industry.source_api; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_instrument_industry.source_api IS '证券行业归属数据来源接口标识。';


--
-- Name: COLUMN rel_instrument_industry.source_record_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_instrument_industry.source_record_id IS '来源系统中的证券或归属记录标识。';


--
-- Name: COLUMN rel_instrument_industry.confidence; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_instrument_industry.confidence IS '来源或映射可信度，范围为 0 到 1。';


--
-- Name: COLUMN rel_instrument_industry.is_primary; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_instrument_industry.is_primary IS '该归属是否为证券在此方案下的主要归属。';


--
-- Name: COLUMN rel_instrument_industry.valid_from; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_instrument_industry.valid_from IS '来源明确提供的归属生效日期。';


--
-- Name: COLUMN rel_instrument_industry.valid_to; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_instrument_industry.valid_to IS '来源明确提供的归属失效日期。';


--
-- Name: rel_news_stock; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.rel_news_stock (
    article_id bigint NOT NULL,
    instrument_id bigint NOT NULL,
    relevance_score numeric(6,5),
    relation_method character varying(24) NOT NULL,
    evidence text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_news_stock_relevance_range CHECK (((relevance_score >= (0)::numeric) AND (relevance_score <= (1)::numeric)))
);


--
-- Name: TABLE rel_news_stock; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.rel_news_stock IS '新闻证券关联表，一篇新闻可关联多只股票，并保存关联方法和相关度。';


--
-- Name: COLUMN rel_news_stock.article_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_news_stock.article_id IS '关联新闻文章。';


--
-- Name: COLUMN rel_news_stock.instrument_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_news_stock.instrument_id IS '关联统一证券维度中的股票标的。';


--
-- Name: COLUMN rel_news_stock.relevance_score; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_news_stock.relevance_score IS '新闻与该标的的相关度，范围为 0 到 1。';


--
-- Name: COLUMN rel_news_stock.relation_method; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_news_stock.relation_method IS '关联依据，例如股票代码、名称规则或模型识别。';


--
-- Name: COLUMN rel_news_stock.evidence; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_news_stock.evidence IS '用于解释该新闻关联标的的匹配依据。';


--
-- Name: COLUMN rel_news_stock.created_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.rel_news_stock.created_at IS '新闻与标的关联创建时间。';


--
-- Name: sync_log; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.sync_log (
    id integer NOT NULL,
    category character varying(32) NOT NULL,
    status character varying(16) NOT NULL,
    started_at timestamp with time zone NOT NULL,
    completed_at timestamp with time zone,
    row_count integer NOT NULL,
    message text
);


--
-- Name: TABLE sync_log; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.sync_log IS '行情同步任务的执行状态、时间和处理记录。';


--
-- Name: COLUMN sync_log.id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.sync_log.id IS '同步任务记录的数据库自增主键。';


--
-- Name: COLUMN sync_log.category; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.sync_log.category IS '同步任务类别，例如股票、指数或分时行情。';


--
-- Name: COLUMN sync_log.status; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.sync_log.status IS '同步任务执行状态，例如运行中、成功或失败。';


--
-- Name: COLUMN sync_log.started_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.sync_log.started_at IS '同步任务开始执行的时间。';


--
-- Name: COLUMN sync_log.completed_at; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.sync_log.completed_at IS '同步任务结束的时间；仍在执行时为空。';


--
-- Name: COLUMN sync_log.row_count; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.sync_log.row_count IS '本次任务成功处理或写入的数据行数。';


--
-- Name: COLUMN sync_log.message; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.sync_log.message IS '任务结果摘要或错误信息；没有补充信息时为空。';


--
-- Name: sync_log_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.sync_log_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: sync_log_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.sync_log_id_seq OWNED BY public.sync_log.id;


--
-- Name: dim_industry industry_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.dim_industry ALTER COLUMN industry_id SET DEFAULT nextval('public.dim_industry_industry_id_seq'::regclass);


--
-- Name: dim_instrument instrument_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.dim_instrument ALTER COLUMN instrument_id SET DEFAULT nextval('public.dim_instrument_instrument_id_seq'::regclass);


--
-- Name: dim_news_source source_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.dim_news_source ALTER COLUMN source_id SET DEFAULT nextval('public.dim_news_source_source_id_seq'::regclass);


--
-- Name: fact_a_stock_daily_bar id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_a_stock_daily_bar ALTER COLUMN id SET DEFAULT nextval('public.fact_a_stock_daily_bar_id_seq'::regclass);


--
-- Name: fact_a_stock_intraday_bar id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_a_stock_intraday_bar ALTER COLUMN id SET DEFAULT nextval('public.fact_a_stock_intraday_bar_id_seq'::regclass);


--
-- Name: fact_dividend_event event_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_dividend_event ALTER COLUMN event_id SET DEFAULT nextval('public.fact_dividend_event_event_id_seq'::regclass);


--
-- Name: fact_financial_metric metric_value_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_financial_metric ALTER COLUMN metric_value_id SET DEFAULT nextval('public.fact_financial_metric_metric_value_id_seq'::regclass);


--
-- Name: fact_financial_report report_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_financial_report ALTER COLUMN report_id SET DEFAULT nextval('public.fact_financial_report_report_id_seq'::regclass);


--
-- Name: fact_hk_index_daily_bar id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_hk_index_daily_bar ALTER COLUMN id SET DEFAULT nextval('public.fact_hk_index_daily_bar_id_seq'::regclass);


--
-- Name: fact_hk_index_intraday_bar id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_hk_index_intraday_bar ALTER COLUMN id SET DEFAULT nextval('public.fact_hk_index_intraday_bar_id_seq'::regclass);


--
-- Name: fact_hk_stock_daily_bar id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_hk_stock_daily_bar ALTER COLUMN id SET DEFAULT nextval('public.fact_hk_stock_daily_bar_id_seq'::regclass);


--
-- Name: fact_hk_stock_intraday_bar id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_hk_stock_intraday_bar ALTER COLUMN id SET DEFAULT nextval('public.fact_hk_stock_intraday_bar_id_seq'::regclass);


--
-- Name: fact_mainland_index_daily_bar id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_mainland_index_daily_bar ALTER COLUMN id SET DEFAULT nextval('public.fact_mainland_index_daily_bar_id_seq'::regclass);


--
-- Name: fact_mainland_index_intraday_bar id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_mainland_index_intraday_bar ALTER COLUMN id SET DEFAULT nextval('public.fact_mainland_index_intraday_bar_id_seq'::regclass);


--
-- Name: fact_market_delayed_snapshot batch_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_market_delayed_snapshot ALTER COLUMN batch_id SET DEFAULT nextval('public.fact_market_delayed_snapshot_batch_id_seq'::regclass);


--
-- Name: fact_news_article article_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_news_article ALTER COLUMN article_id SET DEFAULT nextval('public.fact_news_article_article_id_seq'::regclass);


--
-- Name: fact_news_sentiment sentiment_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_news_sentiment ALTER COLUMN sentiment_id SET DEFAULT nextval('public.fact_news_sentiment_sentiment_id_seq'::regclass);


--
-- Name: fact_shareholder_holding holding_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_shareholder_holding ALTER COLUMN holding_id SET DEFAULT nextval('public.fact_shareholder_holding_holding_id_seq'::regclass);


--
-- Name: fact_technical_indicator result_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_technical_indicator ALTER COLUMN result_id SET DEFAULT nextval('public.fact_technical_indicator_result_id_seq'::regclass);


--
-- Name: fact_technical_rating rating_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_technical_rating ALTER COLUMN rating_id SET DEFAULT nextval('public.fact_technical_rating_rating_id_seq'::regclass);


--
-- Name: fact_valuation_daily valuation_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_valuation_daily ALTER COLUMN valuation_id SET DEFAULT nextval('public.fact_valuation_daily_valuation_id_seq'::regclass);


--
-- Name: hist_instrument_industry membership_history_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.hist_instrument_industry ALTER COLUMN membership_history_id SET DEFAULT nextval('public.hist_instrument_industry_membership_history_id_seq'::regclass);


--
-- Name: sync_log id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sync_log ALTER COLUMN id SET DEFAULT nextval('public.sync_log_id_seq'::regclass);


--
-- Data for Name: alembic_version; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.alembic_version (version_num) VALUES ('20261202_0026');


--
-- Data for Name: collector_fuyao_task; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: collector_task; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: dim_a_stock; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: dim_company_profile; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: dim_financial_metric; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('revenue', '营业收入', 'income', 'currency', '报告期内主营及其他经营业务形成的收入。', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('net_profit', '净利润', 'income', 'currency', '报告期内归属于公司合并报表的净利润。', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('net_profit_parent', '归母净利润', 'income', 'currency', '报告期内归属于母公司股东的净利润。', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('total_assets', '总资产', 'balance', 'currency', '报告期末资产负债表资产总计。', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('total_liabilities', '总负债', 'balance', 'currency', '报告期末资产负债表负债合计。', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('operating_cash_flow', '经营活动现金流量净额', 'cashflow', 'currency', '报告期经营活动产生的现金流量净额。', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('eps_basic', '基本每股收益', 'income', 'currency_per_share', '报告期基本每股收益，币种以来源披露为准。', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('eps_diluted', '稀释每股收益', 'income', 'currency_per_share', '考虑潜在普通股影响后的每股收益。', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('roe', '净资产收益率', 'ratio', 'percent', '净利润与平均股东权益的比率，记录为百分数值。', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('cost_of_revenue', '营业成本', 'income', 'currency', '原始来源字段映射，保留来源口径，缺值不填充', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('gross_profit', '毛利润', 'income', 'currency', '原始来源字段映射，保留来源口径，缺值不填充', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('net_profit_excluding_nonrecurring', '扣除非经常性损益后净利润', 'income', 'currency', '原始来源字段映射，保留来源口径，缺值不填充', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('total_equity', '归属权益及净资产', 'balance', 'currency', '原始来源字段映射，保留来源口径，缺值不填充', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('goodwill', '商誉', 'balance', 'currency', '原始来源字段映射，保留来源口径，缺值不填充', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('book_value_per_share', '每股净资产', 'per_share', 'currency_per_share', '原始来源字段映射，保留来源口径，缺值不填充', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('operating_cash_flow_per_share', '每股经营现金流', 'per_share', 'currency_per_share', '原始来源字段映射，保留来源口径，缺值不填充', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('eps_ttm', '每股收益 TTM', 'per_share', 'currency_per_share', '原始来源字段映射，保留来源口径，缺值不填充', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('gross_margin_percent', '毛利率', 'profitability', 'percent', '原始来源字段映射，保留来源口径，缺值不填充', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('net_margin_percent', '销售净利率', 'profitability', 'percent', '原始来源字段映射，保留来源口径，缺值不填充', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('operating_margin_percent', '营业利润率', 'profitability', 'percent', '原始来源字段映射，保留来源口径，缺值不填充', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('debt_asset_ratio_percent', '资产负债率', 'solvency', 'percent', '原始来源字段映射，保留来源口径，缺值不填充', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('revenue_yoy_percent', '营业收入同比增长', 'growth', 'percent', '原始来源字段映射，保留来源口径，缺值不填充', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('parent_profit_yoy_percent', '归母净利润同比增长', 'growth', 'percent', '原始来源字段映射，保留来源口径，缺值不填充', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('gross_profit_yoy_percent', '毛利润同比增长', 'growth', 'percent', '原始来源字段映射，保留来源口径，缺值不填充', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('roa_percent', '总资产收益率', 'profitability', 'percent', '原始来源字段映射，保留来源口径，缺值不填充', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('roic_percent', '投入资本回报率', 'profitability', 'percent', '原始来源字段映射，保留来源口径，缺值不填充', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('current_ratio', '流动比率', 'solvency', 'ratio', '原始来源字段映射，保留来源口径，缺值不填充', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('quick_ratio', '速动比率', 'solvency', 'ratio', '原始来源字段映射，保留来源口径，缺值不填充', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('equity_multiplier', '权益乘数', 'solvency', 'ratio', '原始来源字段映射，保留来源口径，缺值不填充', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('total_asset_turnover', '总资产周转率', 'operations', 'ratio', '原始来源字段映射，保留来源口径，缺值不填充', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('operating_cash_flow_to_revenue_ratio', '经营现金净流入/营业收入', 'cashflow', 'ratio', '原始来源字段映射，保留来源口径，缺值不填充', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('operating_cash_flow_to_sales_percent', '经营现金流/销售收入百分比', 'cashflow', 'percent', '原始来源字段映射，保留来源口径，缺值不填充', false, '2026-12-30 08:59:31.215321+08');
INSERT INTO public.dim_financial_metric (metric_code, metric_name, statement_type, default_unit, description, is_derived, created_at) VALUES ('effective_tax_rate_percent', '有效所得税率', 'profitability', 'percent', '原始来源字段映射，保留来源口径，缺值不填充', false, '2026-12-30 08:59:31.215321+08');


--
-- Data for Name: dim_hk_index; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: dim_hk_stock; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: dim_industry; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.dim_industry (industry_id, scheme_code, name, parent_id, node_type, source_code, name_en, description, display_order, valid_from, valid_to, is_active) VALUES (1, 'tradingview_cn', '能源矿产', NULL, 'sector', NULL, NULL, NULL, 1, NULL, NULL, true);
INSERT INTO public.dim_industry (industry_id, scheme_code, name, parent_id, node_type, source_code, name_en, description, display_order, valid_from, valid_to, is_active) VALUES (2, 'tradingview_cn', '电子科技', NULL, 'sector', NULL, NULL, NULL, 2, NULL, NULL, true);
INSERT INTO public.dim_industry (industry_id, scheme_code, name, parent_id, node_type, source_code, name_en, description, display_order, valid_from, valid_to, is_active) VALUES (3, 'tradingview_cn', '非耐用消费品', NULL, 'sector', NULL, NULL, NULL, 3, NULL, NULL, true);
INSERT INTO public.dim_industry (industry_id, scheme_code, name, parent_id, node_type, source_code, name_en, description, display_order, valid_from, valid_to, is_active) VALUES (4, 'tradingview_cn', '制造业', NULL, 'sector', NULL, NULL, NULL, 4, NULL, NULL, true);
INSERT INTO public.dim_industry (industry_id, scheme_code, name, parent_id, node_type, source_code, name_en, description, display_order, valid_from, valid_to, is_active) VALUES (5, 'tradingview_cn', '财务', NULL, 'sector', NULL, NULL, NULL, 5, NULL, NULL, true);
INSERT INTO public.dim_industry (industry_id, scheme_code, name, parent_id, node_type, source_code, name_en, description, display_order, valid_from, valid_to, is_active) VALUES (6, 'tradingview_cn', '科技服务', NULL, 'sector', NULL, NULL, NULL, 6, NULL, NULL, true);
INSERT INTO public.dim_industry (industry_id, scheme_code, name, parent_id, node_type, source_code, name_en, description, display_order, valid_from, valid_to, is_active) VALUES (7, 'tradingview_cn', '公用事业', NULL, 'sector', NULL, NULL, NULL, 7, NULL, NULL, true);
INSERT INTO public.dim_industry (industry_id, scheme_code, name, parent_id, node_type, source_code, name_en, description, display_order, valid_from, valid_to, is_active) VALUES (8, 'tradingview_cn', '加工制造业', NULL, 'sector', NULL, NULL, NULL, 8, NULL, NULL, true);
INSERT INTO public.dim_industry (industry_id, scheme_code, name, parent_id, node_type, source_code, name_en, description, display_order, valid_from, valid_to, is_active) VALUES (9, 'tradingview_cn', '非能源矿业', NULL, 'sector', NULL, NULL, NULL, 9, NULL, NULL, true);
INSERT INTO public.dim_industry (industry_id, scheme_code, name, parent_id, node_type, source_code, name_en, description, display_order, valid_from, valid_to, is_active) VALUES (10, 'tradingview_cn', '运输', NULL, 'sector', NULL, NULL, NULL, 10, NULL, NULL, true);
INSERT INTO public.dim_industry (industry_id, scheme_code, name, parent_id, node_type, source_code, name_en, description, display_order, valid_from, valid_to, is_active) VALUES (11, 'tradingview_cn', '配送服务', NULL, 'sector', NULL, NULL, NULL, 11, NULL, NULL, true);
INSERT INTO public.dim_industry (industry_id, scheme_code, name, parent_id, node_type, source_code, name_en, description, display_order, valid_from, valid_to, is_active) VALUES (12, 'tradingview_cn', '健康科技', NULL, 'sector', NULL, NULL, NULL, 12, NULL, NULL, true);
INSERT INTO public.dim_industry (industry_id, scheme_code, name, parent_id, node_type, source_code, name_en, description, display_order, valid_from, valid_to, is_active) VALUES (13, 'tradingview_cn', '耐用消费品', NULL, 'sector', NULL, NULL, NULL, 13, NULL, NULL, true);
INSERT INTO public.dim_industry (industry_id, scheme_code, name, parent_id, node_type, source_code, name_en, description, display_order, valid_from, valid_to, is_active) VALUES (14, 'tradingview_cn', '工业服务', NULL, 'sector', NULL, NULL, NULL, 14, NULL, NULL, true);
INSERT INTO public.dim_industry (industry_id, scheme_code, name, parent_id, node_type, source_code, name_en, description, display_order, valid_from, valid_to, is_active) VALUES (15, 'tradingview_cn', '商业服务', NULL, 'sector', NULL, NULL, NULL, 15, NULL, NULL, true);
INSERT INTO public.dim_industry (industry_id, scheme_code, name, parent_id, node_type, source_code, name_en, description, display_order, valid_from, valid_to, is_active) VALUES (16, 'tradingview_cn', '消费者服务', NULL, 'sector', NULL, NULL, NULL, 16, NULL, NULL, true);
INSERT INTO public.dim_industry (industry_id, scheme_code, name, parent_id, node_type, source_code, name_en, description, display_order, valid_from, valid_to, is_active) VALUES (17, 'tradingview_cn', '零售行业', NULL, 'sector', NULL, NULL, NULL, 17, NULL, NULL, true);
INSERT INTO public.dim_industry (industry_id, scheme_code, name, parent_id, node_type, source_code, name_en, description, display_order, valid_from, valid_to, is_active) VALUES (18, 'tradingview_cn', '健康服务', NULL, 'sector', NULL, NULL, NULL, 18, NULL, NULL, true);
INSERT INTO public.dim_industry (industry_id, scheme_code, name, parent_id, node_type, source_code, name_en, description, display_order, valid_from, valid_to, is_active) VALUES (19, 'tradingview_cn', '通讯', NULL, 'sector', NULL, NULL, NULL, 19, NULL, NULL, true);
INSERT INTO public.dim_industry (industry_id, scheme_code, name, parent_id, node_type, source_code, name_en, description, display_order, valid_from, valid_to, is_active) VALUES (20, 'tradingview_cn', '其他', NULL, 'sector', 'miscellaneous', NULL, '壳公司、投资信托及缺少主要业务的公司；本地股票库当前没有对应成分股。', 20, NULL, NULL, true);


--
-- Data for Name: dim_industry_scheme; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.dim_industry_scheme (scheme_code, name, source, market_scope, taxonomy_version, locale, methodology, source_url, last_synced_at, is_active) VALUES ('tradingview_cn', 'TradingView中国股票分类', 'TradingView', 'CN', 'current', 'zh-CN', 'TradingView中国股票页面的板块、行业和当前成分股归属', 'https://cn.tradingview.com/markets/stocks-china/sectorandindustry-sector/', '2026-12-30 08:59:31.215321+08', true);


--
-- Data for Name: dim_instrument; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: dim_macro_indicator; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: dim_mainland_index; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: dim_news_source; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: dim_security_listing; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: fact_a_stock_daily_bar; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: fact_a_stock_intraday_bar; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: fact_a_stock_quote; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: fact_dividend_event; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: fact_financial_metric; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: fact_financial_report; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: fact_fuyao_observation; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: fact_hk_index_daily_bar; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: fact_hk_index_intraday_bar; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: fact_hk_index_quote; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: fact_hk_stock_daily_bar; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: fact_hk_stock_intraday_bar; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: fact_hk_stock_quote; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: fact_index_breadth_daily; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: fact_industry_daily; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: fact_macro_observation; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: fact_mainland_index_daily_bar; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: fact_mainland_index_intraday_bar; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: fact_mainland_index_quote; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: fact_market_delayed_snapshot; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: fact_news_article; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: fact_news_sentiment; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: fact_shareholder_holding; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: fact_technical_indicator; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: fact_technical_rating; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: fact_valuation_daily; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: hist_instrument_industry; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: market_breadth_snapshot; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: market_community_trend; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: rel_index_constituent; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: rel_industry_mapping; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: rel_instrument_industry; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: rel_news_stock; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: sync_log; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Name: dim_industry_industry_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.dim_industry_industry_id_seq', 20, true);


--
-- Name: dim_instrument_instrument_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.dim_instrument_instrument_id_seq', 1, false);


--
-- Name: dim_news_source_source_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.dim_news_source_source_id_seq', 1, false);


--
-- Name: fact_a_stock_daily_bar_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.fact_a_stock_daily_bar_id_seq', 1, false);


--
-- Name: fact_a_stock_intraday_bar_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.fact_a_stock_intraday_bar_id_seq', 1, false);


--
-- Name: fact_dividend_event_event_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.fact_dividend_event_event_id_seq', 1, false);


--
-- Name: fact_financial_metric_metric_value_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.fact_financial_metric_metric_value_id_seq', 1, false);


--
-- Name: fact_financial_report_report_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.fact_financial_report_report_id_seq', 1, false);


--
-- Name: fact_hk_index_daily_bar_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.fact_hk_index_daily_bar_id_seq', 1, false);


--
-- Name: fact_hk_index_intraday_bar_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.fact_hk_index_intraday_bar_id_seq', 1, false);


--
-- Name: fact_hk_stock_daily_bar_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.fact_hk_stock_daily_bar_id_seq', 1, false);


--
-- Name: fact_hk_stock_intraday_bar_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.fact_hk_stock_intraday_bar_id_seq', 1, false);


--
-- Name: fact_mainland_index_daily_bar_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.fact_mainland_index_daily_bar_id_seq', 1, false);


--
-- Name: fact_mainland_index_intraday_bar_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.fact_mainland_index_intraday_bar_id_seq', 1, false);


--
-- Name: fact_market_delayed_snapshot_batch_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.fact_market_delayed_snapshot_batch_id_seq', 1, false);


--
-- Name: fact_news_article_article_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.fact_news_article_article_id_seq', 1, false);


--
-- Name: fact_news_sentiment_sentiment_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.fact_news_sentiment_sentiment_id_seq', 1, false);


--
-- Name: fact_shareholder_holding_holding_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.fact_shareholder_holding_holding_id_seq', 1, false);


--
-- Name: fact_technical_indicator_result_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.fact_technical_indicator_result_id_seq', 1, false);


--
-- Name: fact_technical_rating_rating_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.fact_technical_rating_rating_id_seq', 1, false);


--
-- Name: fact_valuation_daily_valuation_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.fact_valuation_daily_valuation_id_seq', 1, false);


--
-- Name: hist_instrument_industry_membership_history_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.hist_instrument_industry_membership_history_id_seq', 1, false);


--
-- Name: sync_log_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.sync_log_id_seq', 1, false);


--
-- Name: alembic_version alembic_version_pkc; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alembic_version
    ADD CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num);


--
-- Name: collector_fuyao_task collector_fuyao_task_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.collector_fuyao_task
    ADD CONSTRAINT collector_fuyao_task_pkey PRIMARY KEY (capability, symbol);


--
-- Name: collector_task collector_task_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.collector_task
    ADD CONSTRAINT collector_task_pkey PRIMARY KEY (symbol, kind);


--
-- Name: dim_a_stock dim_a_stock_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.dim_a_stock
    ADD CONSTRAINT dim_a_stock_pkey PRIMARY KEY (symbol);


--
-- Name: dim_company_profile dim_company_profile_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.dim_company_profile
    ADD CONSTRAINT dim_company_profile_pkey PRIMARY KEY (instrument_id);


--
-- Name: dim_financial_metric dim_financial_metric_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.dim_financial_metric
    ADD CONSTRAINT dim_financial_metric_pkey PRIMARY KEY (metric_code);


--
-- Name: dim_hk_index dim_hk_index_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.dim_hk_index
    ADD CONSTRAINT dim_hk_index_pkey PRIMARY KEY (symbol);


--
-- Name: dim_hk_stock dim_hk_stock_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.dim_hk_stock
    ADD CONSTRAINT dim_hk_stock_pkey PRIMARY KEY (symbol);


--
-- Name: dim_industry dim_industry_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.dim_industry
    ADD CONSTRAINT dim_industry_pkey PRIMARY KEY (industry_id);


--
-- Name: dim_industry dim_industry_scheme_code_name_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.dim_industry
    ADD CONSTRAINT dim_industry_scheme_code_name_key UNIQUE (scheme_code, name);


--
-- Name: dim_industry_scheme dim_industry_scheme_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.dim_industry_scheme
    ADD CONSTRAINT dim_industry_scheme_pkey PRIMARY KEY (scheme_code);


--
-- Name: dim_instrument dim_instrument_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.dim_instrument
    ADD CONSTRAINT dim_instrument_pkey PRIMARY KEY (instrument_id);


--
-- Name: dim_macro_indicator dim_macro_indicator_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.dim_macro_indicator
    ADD CONSTRAINT dim_macro_indicator_pkey PRIMARY KEY (code);


--
-- Name: dim_mainland_index dim_mainland_index_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.dim_mainland_index
    ADD CONSTRAINT dim_mainland_index_pkey PRIMARY KEY (symbol);


--
-- Name: dim_news_source dim_news_source_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.dim_news_source
    ADD CONSTRAINT dim_news_source_pkey PRIMARY KEY (source_id);


--
-- Name: dim_security_listing dim_security_listing_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.dim_security_listing
    ADD CONSTRAINT dim_security_listing_pkey PRIMARY KEY (instrument_id);


--
-- Name: fact_a_stock_daily_bar fact_a_stock_daily_bar_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_a_stock_daily_bar
    ADD CONSTRAINT fact_a_stock_daily_bar_pkey PRIMARY KEY (id);


--
-- Name: fact_a_stock_intraday_bar fact_a_stock_intraday_bar_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_a_stock_intraday_bar
    ADD CONSTRAINT fact_a_stock_intraday_bar_pkey PRIMARY KEY (id);


--
-- Name: fact_a_stock_quote fact_a_stock_quote_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_a_stock_quote
    ADD CONSTRAINT fact_a_stock_quote_pkey PRIMARY KEY (symbol);


--
-- Name: fact_dividend_event fact_dividend_event_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_dividend_event
    ADD CONSTRAINT fact_dividend_event_pkey PRIMARY KEY (event_id);


--
-- Name: fact_financial_metric fact_financial_metric_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_financial_metric
    ADD CONSTRAINT fact_financial_metric_pkey PRIMARY KEY (metric_value_id);


--
-- Name: fact_financial_report fact_financial_report_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_financial_report
    ADD CONSTRAINT fact_financial_report_pkey PRIMARY KEY (report_id);


--
-- Name: fact_fuyao_observation fact_fuyao_observation_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_fuyao_observation
    ADD CONSTRAINT fact_fuyao_observation_pkey PRIMARY KEY (capability, symbol);


--
-- Name: fact_hk_index_daily_bar fact_hk_index_daily_bar_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_hk_index_daily_bar
    ADD CONSTRAINT fact_hk_index_daily_bar_pkey PRIMARY KEY (id);


--
-- Name: fact_hk_index_intraday_bar fact_hk_index_intraday_bar_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_hk_index_intraday_bar
    ADD CONSTRAINT fact_hk_index_intraday_bar_pkey PRIMARY KEY (id);


--
-- Name: fact_hk_index_quote fact_hk_index_quote_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_hk_index_quote
    ADD CONSTRAINT fact_hk_index_quote_pkey PRIMARY KEY (symbol);


--
-- Name: fact_hk_stock_daily_bar fact_hk_stock_daily_bar_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_hk_stock_daily_bar
    ADD CONSTRAINT fact_hk_stock_daily_bar_pkey PRIMARY KEY (id);


--
-- Name: fact_hk_stock_intraday_bar fact_hk_stock_intraday_bar_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_hk_stock_intraday_bar
    ADD CONSTRAINT fact_hk_stock_intraday_bar_pkey PRIMARY KEY (id);


--
-- Name: fact_hk_stock_quote fact_hk_stock_quote_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_hk_stock_quote
    ADD CONSTRAINT fact_hk_stock_quote_pkey PRIMARY KEY (symbol);


--
-- Name: fact_index_breadth_daily fact_index_breadth_daily_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_index_breadth_daily
    ADD CONSTRAINT fact_index_breadth_daily_pkey PRIMARY KEY (index_symbol, trade_date);


--
-- Name: fact_macro_observation fact_macro_observation_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_macro_observation
    ADD CONSTRAINT fact_macro_observation_pkey PRIMARY KEY (code, period_end);


--
-- Name: fact_mainland_index_daily_bar fact_mainland_index_daily_bar_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_mainland_index_daily_bar
    ADD CONSTRAINT fact_mainland_index_daily_bar_pkey PRIMARY KEY (id);


--
-- Name: fact_mainland_index_intraday_bar fact_mainland_index_intraday_bar_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_mainland_index_intraday_bar
    ADD CONSTRAINT fact_mainland_index_intraday_bar_pkey PRIMARY KEY (id);


--
-- Name: fact_mainland_index_quote fact_mainland_index_quote_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_mainland_index_quote
    ADD CONSTRAINT fact_mainland_index_quote_pkey PRIMARY KEY (symbol);


--
-- Name: fact_market_delayed_snapshot fact_market_delayed_snapshot_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_market_delayed_snapshot
    ADD CONSTRAINT fact_market_delayed_snapshot_pkey PRIMARY KEY (batch_id);


--
-- Name: fact_news_article fact_news_article_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_news_article
    ADD CONSTRAINT fact_news_article_pkey PRIMARY KEY (article_id);


--
-- Name: fact_news_sentiment fact_news_sentiment_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_news_sentiment
    ADD CONSTRAINT fact_news_sentiment_pkey PRIMARY KEY (sentiment_id);


--
-- Name: fact_shareholder_holding fact_shareholder_holding_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_shareholder_holding
    ADD CONSTRAINT fact_shareholder_holding_pkey PRIMARY KEY (holding_id);


--
-- Name: fact_technical_indicator fact_technical_indicator_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_technical_indicator
    ADD CONSTRAINT fact_technical_indicator_pkey PRIMARY KEY (result_id);


--
-- Name: fact_technical_rating fact_technical_rating_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_technical_rating
    ADD CONSTRAINT fact_technical_rating_pkey PRIMARY KEY (rating_id);


--
-- Name: fact_valuation_daily fact_valuation_daily_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_valuation_daily
    ADD CONSTRAINT fact_valuation_daily_pkey PRIMARY KEY (valuation_id);


--
-- Name: hist_instrument_industry hist_instrument_industry_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.hist_instrument_industry
    ADD CONSTRAINT hist_instrument_industry_pkey PRIMARY KEY (membership_history_id);


--
-- Name: market_breadth_snapshot market_breadth_snapshot_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.market_breadth_snapshot
    ADD CONSTRAINT market_breadth_snapshot_pkey PRIMARY KEY (market);


--
-- Name: market_community_trend market_community_trend_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.market_community_trend
    ADD CONSTRAINT market_community_trend_pkey PRIMARY KEY (market, symbol);


--
-- Name: fact_industry_daily pk_fact_industry_daily; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_industry_daily
    ADD CONSTRAINT pk_fact_industry_daily PRIMARY KEY (industry_id, trade_date, session_code);


--
-- Name: rel_index_constituent rel_index_constituent_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rel_index_constituent
    ADD CONSTRAINT rel_index_constituent_pkey PRIMARY KEY (index_symbol, symbol, snapshot_date);


--
-- Name: rel_industry_mapping rel_industry_mapping_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rel_industry_mapping
    ADD CONSTRAINT rel_industry_mapping_pkey PRIMARY KEY (source_id, target_id);


--
-- Name: rel_instrument_industry rel_instrument_industry_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rel_instrument_industry
    ADD CONSTRAINT rel_instrument_industry_pkey PRIMARY KEY (instrument_id, scheme_code);


--
-- Name: rel_news_stock rel_news_stock_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rel_news_stock
    ADD CONSTRAINT rel_news_stock_pkey PRIMARY KEY (article_id, instrument_id);


--
-- Name: sync_log sync_log_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sync_log
    ADD CONSTRAINT sync_log_pkey PRIMARY KEY (id);


--
-- Name: dim_instrument uq_dim_instrument_type_symbol; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.dim_instrument
    ADD CONSTRAINT uq_dim_instrument_type_symbol UNIQUE (instrument_type, symbol);


--
-- Name: fact_dividend_event uq_dividend_security_hash; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_dividend_event
    ADD CONSTRAINT uq_dividend_security_hash UNIQUE (instrument_id, event_hash);


--
-- Name: fact_a_stock_daily_bar uq_fact_a_stock_daily_symbol_date_adjust; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_a_stock_daily_bar
    ADD CONSTRAINT uq_fact_a_stock_daily_symbol_date_adjust UNIQUE (symbol, trade_date, adjust_mode);


--
-- Name: fact_a_stock_intraday_bar uq_fact_a_stock_intraday_symbol_time; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_a_stock_intraday_bar
    ADD CONSTRAINT uq_fact_a_stock_intraday_symbol_time UNIQUE (symbol, bar_time);


--
-- Name: fact_hk_index_daily_bar uq_fact_hk_index_daily_symbol_date; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_hk_index_daily_bar
    ADD CONSTRAINT uq_fact_hk_index_daily_symbol_date UNIQUE (symbol, trade_date);


--
-- Name: fact_hk_index_intraday_bar uq_fact_hk_index_intraday_symbol_time; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_hk_index_intraday_bar
    ADD CONSTRAINT uq_fact_hk_index_intraday_symbol_time UNIQUE (symbol, bar_time);


--
-- Name: fact_hk_stock_daily_bar uq_fact_hk_stock_daily_symbol_date_adjust; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_hk_stock_daily_bar
    ADD CONSTRAINT uq_fact_hk_stock_daily_symbol_date_adjust UNIQUE (symbol, trade_date, adjust_mode);


--
-- Name: fact_hk_stock_intraday_bar uq_fact_hk_stock_intraday_symbol_time; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_hk_stock_intraday_bar
    ADD CONSTRAINT uq_fact_hk_stock_intraday_symbol_time UNIQUE (symbol, bar_time);


--
-- Name: fact_mainland_index_daily_bar uq_fact_mainland_index_daily_symbol_date; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_mainland_index_daily_bar
    ADD CONSTRAINT uq_fact_mainland_index_daily_symbol_date UNIQUE (symbol, trade_date);


--
-- Name: fact_mainland_index_intraday_bar uq_fact_mainland_index_intraday_symbol_time; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_mainland_index_intraday_bar
    ADD CONSTRAINT uq_fact_mainland_index_intraday_symbol_time UNIQUE (symbol, bar_time);


--
-- Name: fact_financial_report uq_fin_report_instr_period_type_scope_source_rev; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_financial_report
    ADD CONSTRAINT uq_fin_report_instr_period_type_scope_source_rev UNIQUE (instrument_id, report_period, report_type, statement_scope, source, revision_no);


--
-- Name: fact_financial_metric uq_financial_metric_report_metric_segment; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_financial_metric
    ADD CONSTRAINT uq_financial_metric_report_metric_segment UNIQUE (report_id, metric_code, segment_code);


--
-- Name: fact_shareholder_holding uq_holder_period_name_source; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_shareholder_holding
    ADD CONSTRAINT uq_holder_period_name_source UNIQUE (instrument_id, report_date, holder_name, source_api);


--
-- Name: fact_news_article uq_news_article_source_dedupe; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_news_article
    ADD CONSTRAINT uq_news_article_source_dedupe UNIQUE (source_id, dedupe_key);


--
-- Name: fact_news_sentiment uq_news_sentiment_article_model_prompt; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_news_sentiment
    ADD CONSTRAINT uq_news_sentiment_article_model_prompt UNIQUE (article_id, model_name, prompt_version);


--
-- Name: dim_news_source uq_news_source_code; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.dim_news_source
    ADD CONSTRAINT uq_news_source_code UNIQUE (source_code);


--
-- Name: fact_technical_indicator uq_tech_instr_date_interval_adjust_code; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_technical_indicator
    ADD CONSTRAINT uq_tech_instr_date_interval_adjust_code UNIQUE (instrument_id, as_of, "interval", adjust_mode, indicator_code);


--
-- Name: fact_technical_rating uq_tech_rating_instr_period_adjust; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_technical_rating
    ADD CONSTRAINT uq_tech_rating_instr_period_adjust UNIQUE (instrument_id, as_of, "interval", adjust_mode);


--
-- Name: fact_valuation_daily uq_valuation_daily_instrument_date; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_valuation_daily
    ADD CONSTRAINT uq_valuation_daily_instrument_date UNIQUE (instrument_id, trade_date);


--
-- Name: ix_collector_task_claim_order; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_collector_task_claim_order ON public.collector_task USING btree (next_run_at, priority, symbol, kind);


--
-- Name: ix_collector_task_due; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_collector_task_due ON public.collector_task USING btree (status, next_run_at, priority);


--
-- Name: ix_collector_task_lease; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_collector_task_lease ON public.collector_task USING btree (status, lease_until);


--
-- Name: ix_delayed_market_publish; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_delayed_market_publish ON public.fact_market_delayed_snapshot USING btree (market, trade_date, publish_at);


--
-- Name: ix_dim_a_stock_code; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_dim_a_stock_code ON public.dim_a_stock USING btree (code);


--
-- Name: ix_dim_a_stock_market; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_dim_a_stock_market ON public.dim_a_stock USING btree (market);


--
-- Name: ix_dim_hk_index_category; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_dim_hk_index_category ON public.dim_hk_index USING btree (category);


--
-- Name: ix_dim_hk_index_code; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_dim_hk_index_code ON public.dim_hk_index USING btree (code);


--
-- Name: ix_dim_hk_index_market; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_dim_hk_index_market ON public.dim_hk_index USING btree (market);


--
-- Name: ix_dim_hk_stock_code; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_dim_hk_stock_code ON public.dim_hk_stock USING btree (code);


--
-- Name: ix_dim_hk_stock_market; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_dim_hk_stock_market ON public.dim_hk_stock USING btree (market);


--
-- Name: ix_dim_industry_parent; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_dim_industry_parent ON public.dim_industry USING btree (scheme_code, parent_id);


--
-- Name: ix_dim_instrument_market_type; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_dim_instrument_market_type ON public.dim_instrument USING btree (market, instrument_type);


--
-- Name: ix_dim_instrument_security_kind; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_dim_instrument_security_kind ON public.dim_instrument USING btree (market, security_kind);


--
-- Name: ix_dim_mainland_index_category; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_dim_mainland_index_category ON public.dim_mainland_index USING btree (category);


--
-- Name: ix_dim_mainland_index_code; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_dim_mainland_index_code ON public.dim_mainland_index USING btree (code);


--
-- Name: ix_dim_mainland_index_market; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_dim_mainland_index_market ON public.dim_mainland_index USING btree (market);


--
-- Name: ix_dividend_security_exdate; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_dividend_security_exdate ON public.fact_dividend_event USING btree (instrument_id, ex_date);


--
-- Name: ix_fact_a_stock_daily_symbol_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_fact_a_stock_daily_symbol_date ON public.fact_a_stock_daily_bar USING btree (symbol, trade_date);


--
-- Name: ix_fact_a_stock_intraday_symbol_date_time; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_fact_a_stock_intraday_symbol_date_time ON public.fact_a_stock_intraday_bar USING btree (symbol, trade_date, bar_time);


--
-- Name: ix_fact_a_stock_intraday_trade_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_fact_a_stock_intraday_trade_date ON public.fact_a_stock_intraday_bar USING btree (trade_date);


--
-- Name: ix_fact_a_stock_quote_fetched_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_fact_a_stock_quote_fetched_at ON public.fact_a_stock_quote USING btree (fetched_at);


--
-- Name: ix_fact_hk_index_daily_symbol_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_fact_hk_index_daily_symbol_date ON public.fact_hk_index_daily_bar USING btree (symbol, trade_date);


--
-- Name: ix_fact_hk_index_intraday_symbol_date_time; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_fact_hk_index_intraday_symbol_date_time ON public.fact_hk_index_intraday_bar USING btree (symbol, trade_date, bar_time);


--
-- Name: ix_fact_hk_index_quote_fetched_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_fact_hk_index_quote_fetched_at ON public.fact_hk_index_quote USING btree (fetched_at);


--
-- Name: ix_fact_hk_stock_daily_symbol_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_fact_hk_stock_daily_symbol_date ON public.fact_hk_stock_daily_bar USING btree (symbol, trade_date);


--
-- Name: ix_fact_hk_stock_intraday_symbol_date_time; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_fact_hk_stock_intraday_symbol_date_time ON public.fact_hk_stock_intraday_bar USING btree (symbol, trade_date, bar_time);


--
-- Name: ix_fact_hk_stock_intraday_trade_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_fact_hk_stock_intraday_trade_date ON public.fact_hk_stock_intraday_bar USING btree (trade_date);


--
-- Name: ix_fact_hk_stock_quote_fetched_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_fact_hk_stock_quote_fetched_at ON public.fact_hk_stock_quote USING btree (fetched_at);


--
-- Name: ix_fact_mainland_index_daily_symbol_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_fact_mainland_index_daily_symbol_date ON public.fact_mainland_index_daily_bar USING btree (symbol, trade_date);


--
-- Name: ix_fact_mainland_index_intraday_symbol_date_time; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_fact_mainland_index_intraday_symbol_date_time ON public.fact_mainland_index_intraday_bar USING btree (symbol, trade_date, bar_time);


--
-- Name: ix_fact_mainland_index_quote_fetched_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_fact_mainland_index_quote_fetched_at ON public.fact_mainland_index_quote USING btree (fetched_at);


--
-- Name: ix_financial_metric_code_report; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_financial_metric_code_report ON public.fact_financial_metric USING btree (metric_code, report_id);


--
-- Name: ix_financial_report_instrument_period; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_financial_report_instrument_period ON public.fact_financial_report USING btree (instrument_id, report_period);


--
-- Name: ix_fuyao_due; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_fuyao_due ON public.collector_fuyao_task USING btree (capability, next_run_at, priority);


--
-- Name: ix_hist_instrument_industry_instrument; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_hist_instrument_industry_instrument ON public.hist_instrument_industry USING btree (instrument_id, scheme_code, valid_from);


--
-- Name: ix_hist_instrument_industry_node; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_hist_instrument_industry_node ON public.hist_instrument_industry USING btree (industry_id, valid_from, valid_to);


--
-- Name: ix_holder_security_report; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_holder_security_report ON public.fact_shareholder_holding USING btree (instrument_id, report_date);


--
-- Name: ix_instrument_industry_members; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_instrument_industry_members ON public.rel_instrument_industry USING btree (industry_id);


--
-- Name: ix_news_article_global_dedupe_key; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_news_article_global_dedupe_key ON public.fact_news_article USING btree (dedupe_key);


--
-- Name: ix_news_article_published_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_news_article_published_at ON public.fact_news_article USING btree (published_at);


--
-- Name: ix_news_article_source_published; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_news_article_source_published ON public.fact_news_article USING btree (source_id, published_at);


--
-- Name: ix_news_stock_instrument; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_news_stock_instrument ON public.rel_news_stock USING btree (instrument_id, article_id);


--
-- Name: ix_sync_log_category; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_sync_log_category ON public.sync_log USING btree (category);


--
-- Name: ix_tech_indicator_latest; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_tech_indicator_latest ON public.fact_technical_indicator USING btree (instrument_id, "interval", as_of);


--
-- Name: ix_tech_rating_latest; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_tech_rating_latest ON public.fact_technical_rating USING btree (instrument_id, "interval", as_of);


--
-- Name: ix_valuation_daily_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_valuation_daily_date ON public.fact_valuation_daily USING btree (trade_date);


--
-- Name: uq_dim_industry_source_code; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_dim_industry_source_code ON public.dim_industry USING btree (scheme_code, source_code) WHERE (source_code IS NOT NULL);


--
-- Name: dim_company_profile dim_company_profile_instrument_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.dim_company_profile
    ADD CONSTRAINT dim_company_profile_instrument_id_fkey FOREIGN KEY (instrument_id) REFERENCES public.dim_instrument(instrument_id);


--
-- Name: dim_industry dim_industry_parent_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.dim_industry
    ADD CONSTRAINT dim_industry_parent_id_fkey FOREIGN KEY (parent_id) REFERENCES public.dim_industry(industry_id);


--
-- Name: dim_industry dim_industry_scheme_code_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.dim_industry
    ADD CONSTRAINT dim_industry_scheme_code_fkey FOREIGN KEY (scheme_code) REFERENCES public.dim_industry_scheme(scheme_code);


--
-- Name: dim_security_listing dim_security_listing_instrument_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.dim_security_listing
    ADD CONSTRAINT dim_security_listing_instrument_id_fkey FOREIGN KEY (instrument_id) REFERENCES public.dim_instrument(instrument_id) ON DELETE RESTRICT;


--
-- Name: fact_a_stock_daily_bar fact_a_stock_daily_bar_symbol_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_a_stock_daily_bar
    ADD CONSTRAINT fact_a_stock_daily_bar_symbol_fkey FOREIGN KEY (symbol) REFERENCES public.dim_a_stock(symbol) ON DELETE CASCADE;


--
-- Name: fact_a_stock_intraday_bar fact_a_stock_intraday_bar_symbol_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_a_stock_intraday_bar
    ADD CONSTRAINT fact_a_stock_intraday_bar_symbol_fkey FOREIGN KEY (symbol) REFERENCES public.dim_a_stock(symbol) ON DELETE CASCADE;


--
-- Name: fact_a_stock_quote fact_a_stock_quote_symbol_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_a_stock_quote
    ADD CONSTRAINT fact_a_stock_quote_symbol_fkey FOREIGN KEY (symbol) REFERENCES public.dim_a_stock(symbol) ON DELETE CASCADE;


--
-- Name: fact_dividend_event fact_dividend_event_instrument_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_dividend_event
    ADD CONSTRAINT fact_dividend_event_instrument_id_fkey FOREIGN KEY (instrument_id) REFERENCES public.dim_instrument(instrument_id) ON DELETE RESTRICT;


--
-- Name: fact_financial_metric fact_financial_metric_metric_code_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_financial_metric
    ADD CONSTRAINT fact_financial_metric_metric_code_fkey FOREIGN KEY (metric_code) REFERENCES public.dim_financial_metric(metric_code) ON DELETE RESTRICT;


--
-- Name: fact_financial_metric fact_financial_metric_report_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_financial_metric
    ADD CONSTRAINT fact_financial_metric_report_id_fkey FOREIGN KEY (report_id) REFERENCES public.fact_financial_report(report_id) ON DELETE CASCADE;


--
-- Name: fact_financial_report fact_financial_report_instrument_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_financial_report
    ADD CONSTRAINT fact_financial_report_instrument_id_fkey FOREIGN KEY (instrument_id) REFERENCES public.dim_instrument(instrument_id) ON DELETE RESTRICT;


--
-- Name: fact_hk_index_daily_bar fact_hk_index_daily_bar_symbol_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_hk_index_daily_bar
    ADD CONSTRAINT fact_hk_index_daily_bar_symbol_fkey FOREIGN KEY (symbol) REFERENCES public.dim_hk_index(symbol) ON DELETE CASCADE;


--
-- Name: fact_hk_index_intraday_bar fact_hk_index_intraday_bar_symbol_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_hk_index_intraday_bar
    ADD CONSTRAINT fact_hk_index_intraday_bar_symbol_fkey FOREIGN KEY (symbol) REFERENCES public.dim_hk_index(symbol) ON DELETE CASCADE;


--
-- Name: fact_hk_index_quote fact_hk_index_quote_symbol_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_hk_index_quote
    ADD CONSTRAINT fact_hk_index_quote_symbol_fkey FOREIGN KEY (symbol) REFERENCES public.dim_hk_index(symbol) ON DELETE CASCADE;


--
-- Name: fact_hk_stock_daily_bar fact_hk_stock_daily_bar_symbol_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_hk_stock_daily_bar
    ADD CONSTRAINT fact_hk_stock_daily_bar_symbol_fkey FOREIGN KEY (symbol) REFERENCES public.dim_hk_stock(symbol) ON DELETE CASCADE;


--
-- Name: fact_hk_stock_intraday_bar fact_hk_stock_intraday_bar_symbol_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_hk_stock_intraday_bar
    ADD CONSTRAINT fact_hk_stock_intraday_bar_symbol_fkey FOREIGN KEY (symbol) REFERENCES public.dim_hk_stock(symbol) ON DELETE CASCADE;


--
-- Name: fact_hk_stock_quote fact_hk_stock_quote_symbol_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_hk_stock_quote
    ADD CONSTRAINT fact_hk_stock_quote_symbol_fkey FOREIGN KEY (symbol) REFERENCES public.dim_hk_stock(symbol) ON DELETE CASCADE;


--
-- Name: fact_industry_daily fact_industry_daily_industry_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_industry_daily
    ADD CONSTRAINT fact_industry_daily_industry_id_fkey FOREIGN KEY (industry_id) REFERENCES public.dim_industry(industry_id);


--
-- Name: fact_macro_observation fact_macro_observation_code_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_macro_observation
    ADD CONSTRAINT fact_macro_observation_code_fkey FOREIGN KEY (code) REFERENCES public.dim_macro_indicator(code);


--
-- Name: fact_mainland_index_daily_bar fact_mainland_index_daily_bar_symbol_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_mainland_index_daily_bar
    ADD CONSTRAINT fact_mainland_index_daily_bar_symbol_fkey FOREIGN KEY (symbol) REFERENCES public.dim_mainland_index(symbol) ON DELETE CASCADE;


--
-- Name: fact_mainland_index_intraday_bar fact_mainland_index_intraday_bar_symbol_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_mainland_index_intraday_bar
    ADD CONSTRAINT fact_mainland_index_intraday_bar_symbol_fkey FOREIGN KEY (symbol) REFERENCES public.dim_mainland_index(symbol) ON DELETE CASCADE;


--
-- Name: fact_mainland_index_quote fact_mainland_index_quote_symbol_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_mainland_index_quote
    ADD CONSTRAINT fact_mainland_index_quote_symbol_fkey FOREIGN KEY (symbol) REFERENCES public.dim_mainland_index(symbol) ON DELETE CASCADE;


--
-- Name: fact_news_article fact_news_article_source_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_news_article
    ADD CONSTRAINT fact_news_article_source_id_fkey FOREIGN KEY (source_id) REFERENCES public.dim_news_source(source_id) ON DELETE RESTRICT;


--
-- Name: fact_news_sentiment fact_news_sentiment_article_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_news_sentiment
    ADD CONSTRAINT fact_news_sentiment_article_id_fkey FOREIGN KEY (article_id) REFERENCES public.fact_news_article(article_id) ON DELETE CASCADE;


--
-- Name: fact_shareholder_holding fact_shareholder_holding_instrument_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_shareholder_holding
    ADD CONSTRAINT fact_shareholder_holding_instrument_id_fkey FOREIGN KEY (instrument_id) REFERENCES public.dim_instrument(instrument_id);


--
-- Name: fact_technical_indicator fact_technical_indicator_instrument_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_technical_indicator
    ADD CONSTRAINT fact_technical_indicator_instrument_id_fkey FOREIGN KEY (instrument_id) REFERENCES public.dim_instrument(instrument_id);


--
-- Name: fact_technical_rating fact_technical_rating_instrument_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_technical_rating
    ADD CONSTRAINT fact_technical_rating_instrument_id_fkey FOREIGN KEY (instrument_id) REFERENCES public.dim_instrument(instrument_id);


--
-- Name: fact_valuation_daily fact_valuation_daily_instrument_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.fact_valuation_daily
    ADD CONSTRAINT fact_valuation_daily_instrument_id_fkey FOREIGN KEY (instrument_id) REFERENCES public.dim_instrument(instrument_id) ON DELETE RESTRICT;


--
-- Name: hist_instrument_industry hist_instrument_industry_industry_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.hist_instrument_industry
    ADD CONSTRAINT hist_instrument_industry_industry_id_fkey FOREIGN KEY (industry_id) REFERENCES public.dim_industry(industry_id);


--
-- Name: hist_instrument_industry hist_instrument_industry_instrument_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.hist_instrument_industry
    ADD CONSTRAINT hist_instrument_industry_instrument_id_fkey FOREIGN KEY (instrument_id) REFERENCES public.dim_instrument(instrument_id);


--
-- Name: hist_instrument_industry hist_instrument_industry_scheme_code_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.hist_instrument_industry
    ADD CONSTRAINT hist_instrument_industry_scheme_code_fkey FOREIGN KEY (scheme_code) REFERENCES public.dim_industry_scheme(scheme_code);


--
-- Name: rel_industry_mapping rel_industry_mapping_source_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rel_industry_mapping
    ADD CONSTRAINT rel_industry_mapping_source_id_fkey FOREIGN KEY (source_id) REFERENCES public.dim_industry(industry_id);


--
-- Name: rel_industry_mapping rel_industry_mapping_target_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rel_industry_mapping
    ADD CONSTRAINT rel_industry_mapping_target_id_fkey FOREIGN KEY (target_id) REFERENCES public.dim_industry(industry_id);


--
-- Name: rel_instrument_industry rel_instrument_industry_industry_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rel_instrument_industry
    ADD CONSTRAINT rel_instrument_industry_industry_id_fkey FOREIGN KEY (industry_id) REFERENCES public.dim_industry(industry_id);


--
-- Name: rel_instrument_industry rel_instrument_industry_instrument_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rel_instrument_industry
    ADD CONSTRAINT rel_instrument_industry_instrument_id_fkey FOREIGN KEY (instrument_id) REFERENCES public.dim_instrument(instrument_id);


--
-- Name: rel_instrument_industry rel_instrument_industry_scheme_code_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rel_instrument_industry
    ADD CONSTRAINT rel_instrument_industry_scheme_code_fkey FOREIGN KEY (scheme_code) REFERENCES public.dim_industry_scheme(scheme_code);


--
-- Name: rel_news_stock rel_news_stock_article_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rel_news_stock
    ADD CONSTRAINT rel_news_stock_article_id_fkey FOREIGN KEY (article_id) REFERENCES public.fact_news_article(article_id) ON DELETE CASCADE;


--
-- Name: rel_news_stock rel_news_stock_instrument_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rel_news_stock
    ADD CONSTRAINT rel_news_stock_instrument_id_fkey FOREIGN KEY (instrument_id) REFERENCES public.dim_instrument(instrument_id) ON DELETE RESTRICT;


--
-- PostgreSQL database dump complete
--


COMMENT ON COLUMN public.fact_hk_index_daily_bar.volume IS '成交量。';
COMMENT ON COLUMN public.fact_hk_index_intraday_bar.high IS '分钟最高价或点位。';
COMMENT ON COLUMN public.fact_hk_index_intraday_bar.low IS '分钟最低价或点位。';
COMMENT ON COLUMN public.fact_hk_index_intraday_bar.volume IS '分钟成交量。';
COMMENT ON COLUMN public.fact_hk_index_intraday_bar.turnover IS '分钟成交额。';
COMMENT ON COLUMN public.fact_hk_stock_daily_bar.turnover IS '成交额。';
COMMENT ON COLUMN public.fact_hk_stock_intraday_bar.high IS '分钟最高价或点位。';
COMMENT ON COLUMN public.fact_hk_stock_intraday_bar.low IS '分钟最低价或点位。';
COMMENT ON COLUMN public.fact_hk_stock_intraday_bar.volume IS '分钟成交量。';
COMMENT ON COLUMN public.fact_hk_stock_intraday_bar.turnover IS '分钟成交额。';
COMMENT ON COLUMN public.fact_mainland_index_intraday_bar.high IS '分钟最高价或点位。';
COMMENT ON COLUMN public.fact_mainland_index_intraday_bar.low IS '分钟最低价或点位。';
COMMENT ON COLUMN public.fact_mainland_index_intraday_bar.volume IS '分钟成交量。';
COMMENT ON COLUMN public.fact_mainland_index_intraday_bar.turnover IS '分钟成交额。';
COMMIT;
