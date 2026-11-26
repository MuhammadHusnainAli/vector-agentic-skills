# Framework Settings

**Express (express-session + connect-redis)**
```js
app.set("trust proxy", 1);                       // behind a TLS-terminating proxy, so Secure cookies work
app.use(session({
  name: "__Host-session", store: new RedisStore({ client: redis }), secret: [process.env.SESSION_KEY],
  resave: false, saveUninitialized: false, rolling: true,
  cookie: { httpOnly: true, secure: true, sameSite: "lax", path: "/", maxAge: 8 * 3600 * 1000 },
}));
// on login: req.session.regenerate(() => { req.session.userId = user.id; ... })
```

**Django**
```python
SESSION_COOKIE_NAME = "__Host-sessionid"
SESSION_COOKIE_SECURE = SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 8 * 3600
SESSION_ENGINE = "django.contrib.sessions.backends.cache"   # Redis cache backend
CSRF_COOKIE_SECURE = True
CSRF_COOKIE_NAME = "__Host-csrftoken"
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# django.contrib.auth.login() rotates the session key automatically
```

**Rails**
```ruby
Rails.application.config.session_store :redis_store, key: "__Host-session", secure: true, httponly: true,
  same_site: :lax, expire_after: 8.hours
# reset_session on login; protect_from_forgery with: :exception
```

**Spring Boot**
```properties
server.servlet.session.cookie.name=__Host-SESSION
server.servlet.session.cookie.secure=true
server.servlet.session.cookie.http-only=true
server.servlet.session.cookie.same-site=lax
server.servlet.session.timeout=8h
spring.session.store-type=redis
```
Spring Security changes the session ID on authentication by default (`sessionFixation().changeSessionId()`).

**ASP.NET Core**
```csharp
builder.Services.AddAuthentication(CookieAuthenticationDefaults.AuthenticationScheme).AddCookie(o => {
    o.Cookie.Name = "__Host-auth"; o.Cookie.HttpOnly = true; o.Cookie.SecurePolicy = CookieSecurePolicy.Always;
    o.Cookie.SameSite = SameSiteMode.Lax; o.ExpireTimeSpan = TimeSpan.FromHours(8); o.SlidingExpiration = true;
});
builder.Services.AddDataProtection().PersistKeysToStackExchangeRedis(redis);   // shared keys across instances
```

**FastAPI / Starlette**: `SessionMiddleware` stores signed (not encrypted) data in the cookie; for real sessions keep an
opaque ID in a cookie set with `response.set_cookie("__Host-session", sid, httponly=True, secure=True, samesite="lax", path="/")`
and data in Redis.

**Next.js (App Router)**: `cookies().set("__Host-session", sid, { httpOnly: true, secure: true, sameSite: "lax", path: "/", maxAge: 28800 })`
in route handlers/server actions; libraries such as iron-session encrypt cookie sessions.

Local development over http://localhost: browsers treat localhost as a secure context, so `Secure` cookies work in
modern browsers; don't disable Secure in production config to "fix" dev.
