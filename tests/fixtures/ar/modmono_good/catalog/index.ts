export interface PriceList { get(sku: string): number }
export function priceOf(sku: string): number { return sku.length; }
