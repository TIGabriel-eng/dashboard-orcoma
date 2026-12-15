"""Fluxo 'Esqueci a minha senha' do painel administrativo.

Usa as views nativas do Django (token seguro, expiração e validação de senha),
com templates no mesmo visual da tela de login. Os e-mails saem pelo
EMAIL_BACKEND configurado no .env (Resend via SMTP).
"""
from django.contrib.auth import views as auth_views
from django.urls import reverse_lazy

_EXTRA_EMAIL_CONTEXT = {'site_name': 'Grupo Orcoma'}

PasswordResetView = auth_views.PasswordResetView.as_view(
    template_name='core/reset/form.html',
    email_template_name='core/reset/email.txt',
    html_email_template_name='core/reset/email.html',
    subject_template_name='core/reset/email_subject.txt',
    extra_email_context=_EXTRA_EMAIL_CONTEXT,
    success_url=reverse_lazy('password_reset_done'),
)

PasswordResetDoneView = auth_views.PasswordResetDoneView.as_view(
    template_name='core/reset/done.html',
)

PasswordResetConfirmView = auth_views.PasswordResetConfirmView.as_view(
    template_name='core/reset/confirm.html',
    success_url=reverse_lazy('password_reset_complete'),
)

PasswordResetCompleteView = auth_views.PasswordResetCompleteView.as_view(
    template_name='core/reset/complete.html',
)
