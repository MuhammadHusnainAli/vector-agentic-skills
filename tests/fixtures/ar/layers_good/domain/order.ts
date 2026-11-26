export class Order { constructor(readonly id: string) {} }
export interface OrderRepository { save(o: Order): Promise<void> }
