"""Rodadas no TQS em segundo plano (regra do Eng. Rodrigo, 05/12/2026): as janelas de topo do lote são minimizadas
uma vez, sem roubar o foco; caixas de mensagem continuam fechadas; primeiro plano só quando a rodada controla a tela.
`tools/tqs_ponte/janelas.py` vale para todas as frentes (linha de comando em volta do script de rodada)."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "tools" / "tqs_ponte"))
import janelas  # noqa: E402

TQS = r"C:\TQSW\EXEC\X64"
MSG = [("Static", 0xFFFF, "Erro"), ("Button", 1, "OK")]


def test_a_minimizar():
    assert janelas.a_minimizar("TQSFrame", True, False, "TQS - EST-X")
    assert not janelas.a_minimizar("TQSFrame", True, True, "TQS - EST-X")          # já minimizada
    assert not janelas.a_minimizar("TQSFrame", False, False, "TQS - EST-X")        # invisível
    assert not janelas.a_minimizar("Aux", True, False, "  ")                        # auxiliar sem título
    assert not janelas.a_minimizar("#32770", True, False, "Salvar como")           # diálogo fica como está


def _vigia(monkeypatch, abertas, segundo_plano=True):
    minimizadas, fechadas = [], []
    monkeypatch.setattr(janelas.sys, "platform", "win32")
    monkeypatch.setattr(janelas, "_janelas", lambda: abertas)
    monkeypatch.setattr(janelas, "_minimizar", minimizadas.append)
    monkeypatch.setattr(janelas, "_fechar", fechadas.append)
    monkeypatch.setattr(janelas, "_apertar_ok", lambda h: None)
    v = janelas.VigiaDeJanelas(None, segundo_plano=segundo_plano)
    v.inicio = 1000.0
    return v, minimizadas, fechadas


def test_minimiza_as_janelas_do_lote_uma_vez_e_fecha_as_caixas(monkeypatch):
    abertas = [(1, "NGERCRIT", fr"{TQS}\NGERCRIT.EXE", True, 7, 1001.0, "NGERCRIT", [], False),
               (2, "#32770", fr"{TQS}\FCARPIL.EXE", True, 8, 1001.0, "Atenção", MSG, False),
               (3, "TQSFrame", fr"{TQS}\TQS.EXE", True, 9, 900.0, "TQS - EST-OUTRO", [], False),   # aberto antes
               (4, "Notepad", r"C:\Windows\notepad.exe", True, 10, 1001.0, "nota", [], False)]
    v, minimizadas, fechadas = _vigia(monkeypatch, abertas)
    v.varrer()
    assert minimizadas == [1] and fechadas == [2]
    # a pessoa abriu a janela de novo: fica aberta
    abertas[0] = (1, "NGERCRIT", fr"{TQS}\NGERCRIT.EXE", True, 7, 1001.0, "NGERCRIT", [], False)
    v.varrer()
    assert minimizadas == [1] and len(v.minimizadas) == 1 and "NGERCRIT.EXE" in v.minimizadas[0]


def test_primeiro_plano_nao_minimiza(monkeypatch):
    abertas = [(1, "NGERCRIT", fr"{TQS}\NGERCRIT.EXE", True, 7, 1001.0, "NGERCRIT", [], False)]
    v, minimizadas, _ = _vigia(monkeypatch, abertas, segundo_plano=False)
    v.varrer()
    assert minimizadas == []


def test_linha_de_comando_roda_o_comando_na_vigia(monkeypatch, capsys):
    monkeypatch.setattr(janelas.sys, "platform", "linux")
    codigo = janelas.main(["--primeiro-plano", "--", sys.executable, "-c", "import sys; sys.exit(3)"])
    assert codigo == 3 and "vigia: 0 caixa(s)" in capsys.readouterr().out


def test_montar_tem_primeiro_plano_e_segundo_plano_por_padrao():
    texto = (RAIZ / "tools" / "tqs_ponte" / "montar_no_tqs.py").read_text(encoding="utf-8")
    assert "--primeiro-plano" in texto and "SEGUNDO_PLANO = True" in texto


def test_programa_do_tqs_de_outra_rodada_fica_de_fora():
    """Árvore: vigia 99 → gerenciador 50 → FCARPIL 10 (do lote); outra rodada: python 200 → gerenciador 60 → FCARPIL
    11 (fora, mesmo iniciado depois); orfão 12 cujo pai terminou (vale o horário)."""
    exe = fr"{TQS}\FCARPIL.EXE"
    pais = {99: (5, "python.exe"), 50: (99, "GERPRJ.EXE"), 10: (50, "FCARPIL.EXE"),
            200: (5, "python.exe"), 60: (200, "GERPRJ.EXE"), 11: (60, "FCARPIL.EXE"),
            12: (777, "FCARPIL.EXE"), 5: (0, "explorer.exe")}
    assert janelas.e_do_lote(exe, 10, 99, 1001.0, 1000.0, pais)
    assert not janelas.e_do_lote(exe, 11, 99, 1001.0, 1000.0, pais)
    assert janelas.e_do_lote(exe, 12, 99, 1001.0, 1000.0, pais)
    assert not janelas.e_do_lote(exe, 12, 99, 900.0, 1000.0, pais)
    # rodada EST-PB6D: vigia de fora 99 → python montar 300 → TQS.EXE 301 → PESPLER 302: do lote
    pais.update({300: (99, "python.exe"), 301: (300, "TQS.EXE"), 302: (301, "PESPLER.EXE")})
    assert janelas.e_do_lote(exe, 302, 99, 900.0, 1000.0, pais)
    # ciclo na tabela (pid reaproveitado) não trava
    assert not janelas.e_do_lote(exe, 13, 99, 900.0, 1000.0, {13: (14, "A.EXE"), 14: (13, "B.EXE")})


def test_vigia_cega_da_aviso():
    """06/12/2026: a vigia passou o dia sem reconhecer o lote; zero janelas minimizadas em segundo plano avisa."""
    assert "AVISO" in janelas.aviso_sem_janelas(0, True)
    assert janelas.aviso_sem_janelas(0, False) == "" and janelas.aviso_sem_janelas(2, True) == ""
    # rodada EST-PB6E: ler_do_tqs só lê pela API, sem janela nova do TQS: não avisa
    assert janelas.aviso_sem_janelas(0, True, tqs_novas=0) == ""


def test_vigia_de_fora_reconhece_o_lote_pelo_cmd_do_tqs():
    """Cadeia real da rodada EST-PB6D: vigia 99 → python montar 300 → cmd 310 (os.system do TQSUtil) → TQS.EXE 301 →
    PESPLER 302 é do lote; outro python 200 → cmd 210 → TQS.EXE 211 → PESPLER 212 não."""
    exe = fr"{TQS}\PESPLER.EXE"
    pais = {99: (5, "python.exe"), 300: (99, "python.exe"), 310: (300, "cmd.exe"), 301: (310, "TQS.EXE"),
            302: (301, "PESPLER.EXE"), 200: (5, "python.exe"), 210: (200, "cmd.exe"), 211: (210, "TQS.EXE"),
            212: (211, "PESPLER.EXE"), 5: (0, "explorer.exe")}
    assert janelas.e_do_lote(exe, 302, 99, 1001.0, 1000.0, pais)
    assert janelas.e_do_lote(exe, 302, 300, 1001.0, 1000.0, pais)      # a vigia de dentro do montar
    assert not janelas.e_do_lote(exe, 212, 99, 1001.0, 1000.0, pais)
