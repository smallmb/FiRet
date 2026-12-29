// 行情时间轴与交易时段规则为纯函数，供原生组件和尚未迁移的页面共用。
export function toChartTime(value?: any) {
    if (typeof value === 'number')
        return value > 100000000000 ? Math.floor(value / 1000) : value;
    if (typeof value !== 'string')
        return value;
    if (/^\d{4}-\d{2}-\d{2}$/.test(value))
        return value;
    const parsed = Date.parse(value);
    return Number.isFinite(parsed) ? Math.floor(parsed / 1000) : value;
}
export function buildTradingSessionWhitespace(bars?: any, whitespace: any = [], sessionDate?: any, market: any = 'CN', activeSession: any = null) {
    // 参照 Lightweight Charts 官方 WhitespaceData 示例，用无价格点表示未交易分钟。
    if (!Array.isArray(bars) || !bars.length)
        return [];
    const normalizeTime = (value?: any) => toChartTime(value);
    const actualTimes = new Set(bars.map((bar?: any) => String(normalizeTime(bar.time))));
    const emptyPoints = new Map();
    for (const point of Array.isArray(whitespace) ? whitespace : []) {
        const time = normalizeTime(point.time);
        if (!actualTimes.has(String(time)))
            emptyPoints.set(String(time), { time });
    }
    let day = String(sessionDate || '').slice(0, 10);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) {
        const firstTime = normalizeTime(bars[0].time);
        if (typeof firstTime !== 'number')
            return [...emptyPoints.values()].sort((left?: any, right?: any) => left.time - right.time);
        day = new Intl.DateTimeFormat('en-CA', {
            timeZone: 'Asia/Shanghai', year: 'numeric', month: '2-digit', day: '2-digit',
        }).format(new Date(firstTime * 1000));
    }
    const sessions = activeSession?.start && activeSession?.end
        ? [[activeSession.start, activeSession.end]]
        : market === 'HK'
            ? [['09:30', '12:00'], ['13:00', '16:00']]
            : [['09:30', '11:30'], ['13:00', '15:00']];
    for (const [start, end] of sessions) {
        const startTime = Date.parse(`${day}T${start}:00+08:00`) / 1000;
        const endTime = Date.parse(`${day}T${end}:00+08:00`) / 1000;
        for (let time = startTime; time <= endTime; time += 60) {
            const key = String(time);
            if (!actualTimes.has(key) && !emptyPoints.has(key))
                emptyPoints.set(key, { time });
        }
    }
    return [...emptyPoints.values()].sort((left?: any, right?: any) => left.time - right.time);
}
export function mergeChartTimeline(values?: any, whitespace: any = []) {
    // 按官方时间轴顺序合并有值行情与空白时间点，并优先保留真实行情值。
    const timeline = new Map();
    for (const point of whitespace)
        timeline.set(String(point.time), point);
    for (const point of values)
        timeline.set(String(point.time), point);
    const orderValue = (value?: any) => {
        const normalized = toChartTime(value);
        if (typeof normalized === 'number')
            return normalized;
        const parsed = Date.parse(normalized);
        return Number.isFinite(parsed) ? parsed : 0;
    };
    return [...timeline.values()].sort((left?: any, right?: any) => orderValue(left.time) - orderValue(right.time));
}
