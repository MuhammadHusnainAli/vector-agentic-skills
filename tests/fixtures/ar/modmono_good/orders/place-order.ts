import { priceOf } from "@/catalog";
import { z } from "zod";
export function placeOrder(sku: string) { return priceOf(sku); }
