from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("menu/<slug:tenant_slug>/<str:table_code>/", views.home, name="guest-menu"),
    path("manus-routes.json", views.route_manifest, name="route-manifest"),
    path("api/tenants/", views.tenants_api, name="tenants-api"),
    path("api/state/<slug:tenant_slug>/", views.state_api, name="state-api"),
    path("api/menu/<slug:tenant_slug>/", views.menu_api, name="menu-api"),
    path("api/menu/<slug:tenant_slug>/items/", views.menu_item_api, name="menu-item-api"),
    path("api/menu/<slug:tenant_slug>/items/<int:item_id>/", views.menu_item_detail_api, name="menu-item-detail-api"),
    path("api/tables/<slug:tenant_slug>/", views.tables_api, name="tables-api"),
    path("api/tables/<slug:tenant_slug>/<int:table_id>/", views.table_detail_api, name="table-detail-api"),
    path("api/qr/<slug:tenant_slug>/<str:table_code>/", views.qr_api, name="qr-api"),
    path("api/orders/<slug:tenant_slug>/", views.orders_api, name="orders-api"),
    path("api/orders/<slug:tenant_slug>/<int:order_id>/", views.order_detail_api, name="order-detail-api"),
    path("api/orders/<slug:tenant_slug>/<int:order_id>/invoice/", views.order_invoice_api, name="order-invoice-api"),
    path("api/orders/<slug:tenant_slug>/<int:order_id>/payment-qr/", views.payment_qr_api, name="payment-qr-api"),
    path("api/orders/<slug:tenant_slug>/<int:order_id>/payment/", views.order_payment_api, name="order-payment-api"),
    path("api/orders/<slug:tenant_slug>/<int:order_id>/payment/report/", views.order_payment_report_api, name="order-payment-report-api"),
    path("api/orders/<slug:tenant_slug>/<int:order_id>/payment/confirm/", views.order_payment_confirm_api, name="order-payment-confirm-api"),
    path("api/orders/<slug:tenant_slug>/<int:order_id>/feedback/", views.order_feedback_api, name="order-feedback-api"),
    path("api/waiter-calls/<slug:tenant_slug>/", views.waiter_calls_api, name="waiter-calls-api"),
    path("api/waiter-calls/<slug:tenant_slug>/<int:call_id>/", views.waiter_call_detail_api, name="waiter-call-detail-api"),
    path("api/settings/<slug:tenant_slug>/", views.settings_api, name="settings-api"),
]
