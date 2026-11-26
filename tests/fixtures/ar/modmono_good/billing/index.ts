import type { OrderPlaced } from "../orders";
export interface InvoiceRepository { save(id: string): void }
export class BillingService { bill(e: OrderPlaced) { return e.total; } }
