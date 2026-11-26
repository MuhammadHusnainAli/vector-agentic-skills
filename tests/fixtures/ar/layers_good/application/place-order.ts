import { Order, OrderRepository } from "@/domain/order";
export class PlaceOrder { constructor(private repo: OrderRepository) {} run(id: string) { return this.repo.save(new Order(id)); } }
