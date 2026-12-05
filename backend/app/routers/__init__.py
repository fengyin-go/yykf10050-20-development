"""业务路由汇总：先例接口先于通用资源路由注册，领域服务完成分派。"""
from __future__ import annotations

from app.routers import precedent, resource

ROUTERS = [precedent, resource]
