# Refactoring Legacy Code

## Before (TypeScript)

```ts
export class InvoiceService {
  async sendOverdueReminders() {
    const db = new Pool({ connectionString: process.env.DATABASE_URL });
    const overdue = await db.query("select * from invoices where due < now() and paid = false");
    for (const inv of overdue.rows) {
      if (Date.now() - inv.due.getTime() > 30 * 86400_000) await new Mailer(process.env.SMTP!).send(inv.email, "Final reminder");
    }
  }
}
```
Untestable: database, environment, clock and SMTP are all hidden.

## Steps

1. **Characterise** with an integration test if possible.
2. **Introduce seams with defaults** so existing callers keep working:
   ```ts
   constructor(private invoices: InvoiceRepository = new PgInvoiceRepository(defaultPool()),
               private mailer: Mailer = new SmtpMailer(process.env.SMTP!),
               private clock: () => Date = () => new Date()) {}
   ```
3. **Move logic to use injected dependencies**:
   ```ts
   async sendOverdueReminders() {
     for (const inv of await this.invoices.overdue(this.clock()))
       if (daysBetween(inv.due, this.clock()) > 30) await this.mailer.send(inv.email, "Final reminder");
   }
   ```
4. **Unit test** with fakes and a fixed clock.
5. **Move construction to the composition root**; remove the defaults once all callers inject.

## Python

```python
class InvoiceService:
    def __init__(self, invoices: InvoiceRepository, mailer: Mailer, clock: Callable[[], datetime]):
        ...
# composition root (FastAPI)
def get_invoice_service(db=Depends(get_session)) -> InvoiceService:
    return InvoiceService(SqlInvoiceRepository(db), SmtpMailer(settings.smtp_url), lambda: datetime.now(UTC))
```

## Java

Replace `LocalDate.now()` with an injected `java.time.Clock`; replace `new RestTemplate()` with a constructor-injected
client; tests use `Clock.fixed(...)`.

## Seams for code you can't change yet

- Extract and override (subclass in tests) as a temporary seam.
- Wrap static APIs in thin adapters (`SystemClock implements Clock`).
- Parameterise from above: pass the value (current time, config) instead of the source.

## Settings

Inject typed settings objects (`InvoiceSettings{reminderDays: 30}`) validated at startup, not raw environment lookups
throughout the code.
