// 商品详情使用显式业务字段，模板快照不携带 DOM、样式类名或事件代码。
export interface InstrumentMetric {label:string;value:string}
export interface InstrumentCard {href:string;title:string;text:string;image:string}
export interface InstrumentSection {id:string;title:string;kind:string;metrics:InstrumentMetric[];paragraphs:string[];cards:InstrumentCard[];links:{href:string;text:string}[];tables:string[][][];subheadings:string[]}
export interface InstrumentReference {name:string;slug:string;logo:string;tabs:{title:string;tab:string}[];sections:InstrumentSection[]}
export interface BreadthData {index_symbol:string;computed_at?:string;payload:{metrics:Record<string,number|null>;session_date:string;sample_size:number;universe_size:number;chart?:{label:string;newHigh:number|null;newLow:number|null;highLowPercent:number|null}[]}}
