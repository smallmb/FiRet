// 画布绘制只消费 Vue 状态；工具栏、指针事件与生命周期由 Vue 组件管理。
export interface Candle {open:number;high:number;low:number;close:number;volume:number;date:Date}
export interface ChartPoint {index:number;price:number}
export interface Drawing {tool:string;a:ChartPoint;b:ChartPoint}
export interface PaintState {candles:Candle[];visible:number;offset:number;type:string;sma:boolean;dark:boolean;hidden:boolean;drawings:Drawing[];draft:Drawing|null;cursor:{x:number;y:number}|null;onHover?:(bar:Candle)=>void}
export interface Metrics {width:number;height:number;start:number;count:number;plotTop:number;plotHeight:number;minPrice:number;maxPrice:number}
export function paintChart(canvas:HTMLCanvasElement,state:PaintState):Metrics|null {
 const ctx=canvas.getContext('2d');if(!ctx)return null;
 const {candles,visible,offset,type,sma,dark,hidden,drawings,draft,cursor}=state;
 let width=0,height=0,plotHeight=0,plotTop=115,minPrice=0,maxPrice=0,start=0,view:Candle[]=[];
 function priceY(price:number){return plotTop+(maxPrice-price)/(maxPrice-minPrice)*(plotHeight-plotTop-20)}
 function yPrice(y:number){return maxPrice-(y-plotTop)/(plotHeight-plotTop-20)*(maxPrice-minPrice)}
 function pointX(index:number){return 8+(index-start+.5)*(width-78)/view.length}

            const rect = canvas.getBoundingClientRect(), scale = devicePixelRatio || 1;
            width = rect.width;
            height = rect.height;
            if (!width || !height)
                return null;
            canvas.width = Math.round(width * scale);
            canvas.height = Math.round(height * scale);
            ctx.scale(scale, scale);
            const bg = dark ? '#000000' : '#ffffff', grid = dark ? '#242833' : '#f0f3fa', text = dark ? '#9598a1' : '#787b86';
            ctx.fillStyle = bg;
            ctx.fillRect(0, 0, width, height);
            ctx.font = '11px Arial';
            start = Math.max(0, candles.length - visible - offset);
            view = candles.slice(start, Math.min(candles.length, start + visible));
            if (!view.length)
                return null;
            const high = Math.max(...view.map((c?: any) => c.high)), low = Math.min(...view.map((c?: any) => c.low)), spread = high - low;
            maxPrice = high + spread * .12;
            minPrice = low - spread * .12;
            plotTop = Math.min(115, height * .24);
            plotHeight = Math.max(plotTop + 35, height - Math.min(110, height * .2));
            // 按可见数据的价格范围绘制坐标，缩放与平移使用相同映射。
            ctx.strokeStyle = grid;
            ctx.lineWidth = 1;
            for (let i = 0; i < 7; i++) {
                const price = minPrice + (maxPrice - minPrice) * i / 6, y = priceY(price);
                ctx.beginPath();
                ctx.moveTo(0, Math.round(y) + .5);
                ctx.lineTo(width - 65, y);
                ctx.stroke();
                ctx.fillStyle = text;
                ctx.fillText(price.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 }), width - 60, y + 4);
            }
            for (let i = 0; i < 8; i++) {
                const index = Math.floor(view.length * i / 8), x = pointX(start + index);
                ctx.beginPath();
                ctx.moveTo(x, 0);
                ctx.lineTo(x, height - 29);
                ctx.stroke();
                ctx.fillStyle = text;
                ctx.fillText(view[index].date.toLocaleDateString('zh-CN', { month: 'short', day: 'numeric', timeZone: 'UTC' }), x - 14, height - 10);
            }
            const step = (width - 78) / view.length, bar = Math.max(1, Math.min(12, step * .72));
            const maxVolume = Math.max(...view.map((c?: any) => c.volume));
            view.forEach((c?: any, i?: any) => {
                const x = pointX(start + i), up = c.close >= c.open, color = up ? '#089981' : '#f23645';
                ctx.fillStyle = up ? '#08998165' : '#f2364565';
                const vol = c.volume / maxVolume * 65;
                ctx.fillRect(x - bar / 2, height - 30 - vol, bar, vol);
                if (type === 'candles') {
                    ctx.strokeStyle = color;
                    ctx.fillStyle = color;
                    ctx.beginPath();
                    ctx.moveTo(x, priceY(c.high));
                    ctx.lineTo(x, priceY(c.low));
                    ctx.stroke();
                    ctx.fillRect(x - bar / 2, priceY(Math.max(c.open, c.close)), bar, Math.max(1, Math.abs(priceY(c.open) - priceY(c.close))));
                }
            });
            if (type === 'line') {
                ctx.strokeStyle = '#2962ff';
                ctx.lineWidth = 2;
                ctx.beginPath();
                view.forEach((c?: any, i?: any) => { const x = pointX(start + i), y = priceY(c.close); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
                ctx.stroke();
            }
            if (sma) {
                ctx.strokeStyle = '#e6a23c';
                ctx.lineWidth = 1.5;
                ctx.beginPath();
                let begun = false;
                view.forEach((_c?: any, i?: any) => {
                    const index = start + i;
                    if (index < 19)
                        return null;
                    const avg = candles.slice(index - 19, index + 1).reduce((sum?: any, k?: any) => sum + k.close, 0) / 20;
                    const x = pointX(index), y = priceY(avg);
                    begun ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
                    begun = true;
                });
                ctx.stroke();
            }
            if (!hidden)
                [...drawings, ...(draft ? [draft] : [])].forEach((line?: any) => {
                    ctx.strokeStyle = '#2962ff';
                    ctx.lineWidth = 1.5;
                    const x1 = pointX(line.a.index), x2 = pointX(line.b.index), y1 = priceY(line.a.price), y2 = priceY(line.b.price);
                    if (line.tool === 'fib') {
                        [0, .236, .382, .5, .618, 1].forEach((ratio?: any) => { const y = y1 + (y2 - y1) * ratio; ctx.beginPath(); ctx.moveTo(x1, y); ctx.lineTo(x2, y); ctx.stroke(); ctx.fillStyle = '#2962ff'; ctx.fillText(String(ratio), x1 + 4, y - 4); });
                    }
                    else {
                        ctx.beginPath();
                        ctx.moveTo(line.tool === 'horizontal' ? 0 : x1, y1);
                        ctx.lineTo(line.tool === 'horizontal' ? width - 70 : x2, line.tool === 'horizontal' ? y1 : y2);
                        ctx.stroke();
                    }
                });
            const last = view.at(-1)!, y = priceY(last.close);
            ctx.strokeStyle = last.close >= last.open ? '#089981' : '#f23645';
            ctx.setLineDash([3, 3]);
            ctx.beginPath();
            ctx.moveTo(0, y);
            ctx.lineTo(width - 65, y);
            ctx.stroke();
            ctx.setLineDash([]);
            ctx.fillStyle = ctx.strokeStyle;
            ctx.fillRect(width - 65, y - 11, 65, 22);
            ctx.fillStyle = '#fff';
            ctx.fillText(last.close.toFixed(2), width - 60, y + 4);
            if (cursor && cursor.x < width - 70) {
                ctx.strokeStyle = '#9598a1';
                ctx.setLineDash([4, 4]);
                ctx.beginPath();
                ctx.moveTo(cursor.x, 0);
                ctx.lineTo(cursor.x, height - 29);
                ctx.moveTo(0, cursor.y);
                ctx.lineTo(width - 65, cursor.y);
                ctx.stroke();
                ctx.setLineDash([]);
                const index = Math.min(view.length - 1, Math.max(0, Math.floor((cursor.x - 8) / step)));
                state.onHover?.(view[index]!);
                ctx.fillStyle = dark ? '#363a45' : '#131722';
                ctx.fillRect(width - 65, cursor.y - 10, 65, 20);
                ctx.fillStyle = '#fff';
                ctx.fillText(yPrice(cursor.y).toFixed(2), width - 60, cursor.y + 4);
            }
            else
                state.onHover?.(last);

 return {width,height,start,count:view.length,plotTop,plotHeight,minPrice,maxPrice};
}
