import { PrismaClient } from "@prisma/client";
import type { Order, OrderRepository } from "../domain/order";
export class PrismaOrderRepository implements OrderRepository { constructor(private db: PrismaClient) {} async save(o: Order) {} }
