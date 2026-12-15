from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.admin import _acessos_humanos, _periodo_comparacao, _resumir_ua, _variacao
from core.models import NewsletterInscricao, PageView

SP = ZoneInfo('America/Sao_Paulo')
UA_CHROME = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'


class PeriodoComparacaoTests(TestCase):
    def test_mes_compara_mesmo_intervalo_do_mes_anterior(self):
        start = datetime(2026, 11, 1, tzinfo=SP)
        end = datetime(2026, 11, 7, 12, tzinfo=SP)
        prev_start, prev_end = _periodo_comparacao(start, end, 'mes')
        self.assertEqual(prev_start, datetime(2026, 10, 1, tzinfo=SP))
        self.assertEqual(prev_end, datetime(2026, 10, 7, 12, tzinfo=SP))

    def test_mes_anterior_com_menos_dias_nao_passa_do_inicio_atual(self):
        # 31/mar comparado com fevereiro (28 dias) não pode invadir março
        start = datetime(2026, 3, 1, tzinfo=SP)
        end = datetime(2026, 3, 31, 23, tzinfo=SP)
        prev_start, prev_end = _periodo_comparacao(start, end, 'mes')
        self.assertEqual(prev_start, datetime(2026, 2, 1, tzinfo=SP))
        self.assertLessEqual(prev_end, start)

    def test_janeiro_compara_com_dezembro_do_ano_anterior(self):
        start = datetime(2026, 1, 1, tzinfo=SP)
        end = datetime(2026, 1, 3, tzinfo=SP)
        prev_start, _ = _periodo_comparacao(start, end, 'mes')
        self.assertEqual(prev_start, datetime(2025, 12, 1, tzinfo=SP))

    def test_dia_compara_com_o_dia_anterior(self):
        start = datetime(2026, 11, 7, tzinfo=SP)
        end = datetime(2026, 11, 7, 10, tzinfo=SP)
        prev_start, prev_end = _periodo_comparacao(start, end, 'dia')
        self.assertEqual(prev_start, datetime(2026, 11, 6, tzinfo=SP))
        self.assertEqual(prev_end, datetime(2026, 11, 6, 10, tzinfo=SP))


class HelpersTests(TestCase):
    def test_variacao(self):
        self.assertEqual(_variacao(248, 42), 490)
        self.assertEqual(_variacao(5, 0), 100)
        self.assertEqual(_variacao(0, 0), 0)
        self.assertEqual(_variacao(50, 100), -50)

    def test_resumir_ua(self):
        self.assertEqual(_resumir_ua(UA_CHROME), ('Chrome', 'Windows', 'Computador'))
        iphone = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'
        self.assertEqual(_resumir_ua(iphone), ('Safari', 'iOS', 'Celular'))
        self.assertEqual(_resumir_ua(''), ('Outro', 'Outro', 'Computador'))

    def test_acessos_humanos_remove_bots_internos_e_sem_ua(self):
        PageView.objects.create(path='/', ip_address='200.1.1.1', user_agent=UA_CHROME)
        PageView.objects.create(path='/', ip_address='127.0.0.1', user_agent=UA_CHROME)
        PageView.objects.create(path='/', ip_address='66.1.1.1', user_agent='Googlebot/2.1')
        PageView.objects.create(path='/', ip_address='66.1.1.2', user_agent='')
        self.assertEqual(_acessos_humanos(PageView.objects.all()).count(), 1)


class AcessosViewTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_superuser(
            username='admin_teste', email='admin@teste.local', password='senha-teste-123'
        )
        self.client.force_login(self.user)
        PageView.objects.create(path='/', ip_address='200.1.1.1', user_agent=UA_CHROME)
        PageView.objects.create(path='/#/blog', ip_address='200.1.1.2', user_agent=UA_CHROME)

    def test_pagina_de_acessos_mostra_visitas(self):
        resp = self.client.get(reverse('orcoma_admin:acessos'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context['total_visitas'], 2)
        self.assertEqual(resp.context['pessoas'], 2)
        self.assertContains(resp, '200.1.1.1')
        self.assertContains(resp, 'Chrome')

    def test_card_do_dashboard_aponta_para_acessos(self):
        resp = self.client.get(reverse('orcoma_admin:index'))
        self.assertContains(resp, reverse('orcoma_admin:acessos'))

    def test_usuario_sem_permissao_recebe_403(self):
        Usuario = get_user_model()
        comum = Usuario.objects.create_user(username='comum_teste', email='comum@teste.local', password='senha-teste-123')
        comum.is_staff = True  # entra no admin, mas sem a permissão de acessos
        comum.save(update_fields=['is_staff'])
        self.client.force_login(comum)
        resp = self.client.get(reverse('orcoma_admin:acessos'))
        self.assertEqual(resp.status_code, 403)

    def test_exportar_acessos_csv(self):
        resp = self.client.post(
            reverse('admin:core_pageview_changelist'),
            {'action': 'exportar_acessos_csv', '_selected_action': list(PageView.objects.values_list('pk', flat=True))},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp['Content-Type'], 'text/csv; charset=utf-8')
        self.assertIn(b'200.1.1.1', resp.content)

    def test_exportar_newsletter_csv_inclui_celular_e_cnpj(self):
        NewsletterInscricao.objects.create(email='cliente@exemplo.com', nome='Ana', celular='11999999999', cnpj='12345678000199', origem='footer')
        resp = self.client.post(
            reverse('admin:core_newsletterinscricao_changelist'),
            {'action': 'exportar_newsletter_csv', '_selected_action': list(NewsletterInscricao.objects.values_list('pk', flat=True))},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b'11999999999', resp.content)
        self.assertIn(b'12345678000199', resp.content)
