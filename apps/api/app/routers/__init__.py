from app.routers import admin, auth, businesses, editor, interview, ops, publish, settings, sites

ROUTERS = [auth.router, settings.router, businesses.router, interview.router, sites.router, editor.router,
           publish.router, ops.router, admin.router]
