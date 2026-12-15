"""
URL configuration for orcoma_admin project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.urls import path, include, re_path
from django.conf import settings
from django.views.static import serve as static_serve
from django.views.generic import RedirectView
from core.admin import admin_site
from core import reset_views

urlpatterns = [
    # A raiz sempre redireciona para o painel administrativo
    path('', RedirectView.as_view(url='/admin/', permanent=False)),
    # Esqueci a minha senha (antes do admin/ para não cair nas rotas do admin)
    path('admin/password_reset/', reset_views.PasswordResetView, name='admin_password_reset'),
    path('admin/password_reset/done/', reset_views.PasswordResetDoneView, name='password_reset_done'),
    path('admin/reset/<uidb64>/<token>/', reset_views.PasswordResetConfirmView, name='password_reset_confirm'),
    path('admin/reset/done/', reset_views.PasswordResetCompleteView, name='password_reset_complete'),
    path('admin/', admin_site.urls),
    path('ckeditor5/', include('django_ckeditor_5.urls')),
    path('', include('core.urls')),
]

# Serve os arquivos de mídia também em produção. O helper `static()` é no-op
# com DEBUG=False (retorna []); por isso registramos a rota via re_path,
# padrão recomendado para produção em deploy simples.
urlpatterns += [
    re_path(
        r'^media/(?P<path>.*)$',
        static_serve,
        kwargs={'document_root': settings.MEDIA_ROOT},
    ),
]
