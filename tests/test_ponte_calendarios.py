import json
import sys
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ponte_calendarios import core
from ponte_calendarios.cli import main as cli_main
from ponte_calendarios.server import fazer_handler


class TestParse(unittest.TestCase):
    def test_evento_simples(self):
        evs = core.parse_ics(core.DEMO_TRABALHO, "trabalho")
        titulos = [e["titulo"] for e in evs]
        self.assertIn("Reunião de equipe", titulos)
        self.assertEqual(evs[0]["local"], "Sala 3")

    def test_recorrencia_diaria_count(self):
        evs = [e for e in core.parse_ics(core.DEMO_TRABALHO, "t")
               if e["titulo"] == "Standup diária"]
        self.assertEqual(len(evs), 3)
        self.assertEqual(evs[-1]["inicio"].day, 17)

    def test_recorrencia_semanal(self):
        evs = [e for e in core.parse_ics(core.DEMO_FAMILIA, "f") if e["recorrente"]]
        self.assertEqual(len(evs), 2)
        self.assertEqual((evs[1]["inicio"] - evs[0]["inicio"]).days, 7)

    def test_dia_inteiro(self):
        evs = [e for e in core.parse_ics(core.DEMO_PESSOAL, "p") if e["dia_inteiro"]]
        self.assertEqual(len(evs), 1)
        self.assertEqual((evs[0]["fim"] - evs[0]["inicio"]).days, 1)

    def test_linha_dobrada_e_escape(self):
        ics = ("BEGIN:VCALENDAR\nBEGIN:VEVENT\nUID:x\nDTSTART:20261215T100000Z\n"
               "SUMMARY:Reunião\\, parte um\n continua aqui\nEND:VEVENT\nEND:VCALENDAR\n")
        evs = core.parse_ics(ics, "a")
        self.assertEqual(evs[0]["titulo"], "Reunião, parte umcontinua aqui")

    def test_sem_dtstart_erro(self):
        with self.assertRaises(core.ErroCalendario):
            core.parse_ics("BEGIN:VEVENT\nSUMMARY:x\nEND:VEVENT\n", "a")

    def test_data_invalida_erro(self):
        with self.assertRaises(core.ErroCalendario):
            core.parse_data("15/12/2026")


class TestUniao(unittest.TestCase):
    def test_demo_valores(self):
        d = core.demo()
        self.assertEqual(d["total_eventos"], 10)
        self.assertEqual(d["duplicados_removidos"], 1)
        self.assertEqual(d["por_agenda"],
                         {"familia": 3, "pessoal": 2, "trabalho": 5})
        self.assertTrue(d["simulacao_local"])

    def test_conflito_demo(self):
        d = core.demo()
        self.assertEqual(d["total_conflitos"], 1)
        c = d["conflitos"][0]
        self.assertEqual({c["a"], c["b"]}, {"Reunião de equipe", "Dentista"})
        self.assertEqual(c["minutos"], 30)

    def test_encostar_nao_e_conflito(self):
        ics = ("BEGIN:VEVENT\nUID:1\nDTSTART:20261215T100000Z\nDTEND:20261215T110000Z\n"
               "SUMMARY:A\nEND:VEVENT\nBEGIN:VEVENT\nUID:2\nDTSTART:20261215T110000Z\n"
               "DTEND:20261215T120000Z\nSUMMARY:B\nEND:VEVENT\n")
        eventos, _ = core.unir({"a": ics})
        self.assertEqual(core.conflitos(eventos), [])

    def test_livres_demo(self):
        d = core.demo()
        janelas = [(j["de"], j["ate"], j["minutos"])
                   for j in d["livres_no_dia"]["janelas"]]
        self.assertEqual(janelas, [("08:00", "09:00", 60),
                                   ("09:30", "12:00", 150),
                                   ("15:30", "20:00", 270)])

    def test_exportar_roundtrip(self):
        eventos, _ = core.unir(core.DEMO_CALENDARIOS)
        relidos = core.parse_ics(core.exportar_ics(eventos), "mesclada")
        self.assertEqual(len(relidos), len(eventos))

    def test_mascarar_url(self):
        url = "https://cal.exemplo.com/ics?token=segredo123&x=1"
        mascarada = core.mascarar_url(url)
        self.assertNotIn("segredo123", mascarada)
        self.assertIn("••••", mascarada)
        self.assertNotIn("senha123",
                         core.mascarar_url("https://u:senha123@h/ics"))

    def test_grafico_deterministico(self):
        self.assertEqual(core.grafico_svg(), core.grafico_svg())
        self.assertIn("10 eventos unificados", core.grafico_svg())


class TestCliServidor(unittest.TestCase):
    def test_cli_demo_e_version(self):
        self.assertEqual(cli_main(["demo"]), 0)
        self.assertEqual(cli_main(["--version"]), 0)
        self.assertEqual(cli_main(["comando-que-nao-existe"]), 2)

    def test_servidor_health_demo_analisar(self):
        servidor = ThreadingHTTPServer(("127.0.0.1", 0), fazer_handler())
        porta = servidor.server_address[1]
        fio = threading.Thread(target=servidor.serve_forever, daemon=True)
        fio.start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{porta}/api/health") as r:
                self.assertTrue(json.load(r)["ok"])
            with urllib.request.urlopen(f"http://127.0.0.1:{porta}/api/demo") as r:
                self.assertEqual(json.load(r)["total_eventos"], 10)
            with urllib.request.urlopen(f"http://127.0.0.1:{porta}/") as r:
                self.assertIn("Ponte de Calendários", r.read().decode())
            pedido = urllib.request.Request(
                f"http://127.0.0.1:{porta}/api/analisar",
                data=json.dumps({"ics": core.DEMO_FAMILIA}).encode(),
                headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(pedido) as r:
                self.assertEqual(json.load(r)["total_eventos"], 3)
        finally:
            servidor.shutdown()


if __name__ == "__main__":
    unittest.main()
