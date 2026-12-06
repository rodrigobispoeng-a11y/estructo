"""PB.2b: correções da rodada PB.2 no TQS V26 (05/12/2026).

- Viga alavanca VA1 com número 0 parou a extração gráfica (FXEXTME) da Fundação; sem ela o lote passou → elemento
  sem nome «V<n>» vai com o próximo número livre da planta e o nome como título.
- Caixas «arquivo não encontrado» (FCARPIL, PESPLER) ficaram abertas no lote → vigia fecha as caixas de mensagem dos
  programas do lote e copia o texto para o registro (pedido do Eng. Rodrigo: nada de janela de erro no segundo plano).
"""
from __future__ import annotations

import importlib.util
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "tools" / "tqs_ponte"))
_spec = importlib.util.spec_from_file_location("montar_no_tqs", RAIZ / "tools" / "tqs_ponte" / "montar_no_tqs.py")
mt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mt)
import janelas  # noqa: E402


def test_numeros_livres_depois_do_maior_v_da_planta():
    """V1, V3, VA1, V2A: os números livres começam no 4 (o maior «V<n>» é o V3), um por elemento sem número."""
    livres = mt._numeros_livres(["V1", "V3", "VA1", "V2A"])
    assert [next(livres), next(livres)] == [4, 5]
    assert next(mt._numeros_livres([])) == 1


def test_viga_sem_numero_vai_com_o_proximo_livre_e_o_nome_no_titulo():
    dados = {"formato": "estructo-ida-tqs", "edificio": {"nome": "X"}, "casos": [], "pilares": [], "avisos": [],
             "plantas": [{"nome": "Fundação", "pe_direito": 300, "classe": "Fundação", "repeticoes": 1,
                          "lajes": [], "fundacoes": [],
                          "vigas": [{"nome": n, "pontos": [[0, 0], [100 * i + 100, 0]], "b": 20, "h": 60}
                                    for i, n in enumerate(("V2", "VA1", "V5", "VB1"))]}]}
    ops, _ = mt.plano(dados)
    assert {op[2]: op[3:5] for op in ops if op[0] == "viga"} == {
        "V2": (2, ""), "VA1": (6, "VA1"), "V5": (5, ""), "VB1": (7, "VB1")}


MSG = [("Static", 0x14, ""), ("Static", 0xFFFF, "Arquivo não encontrado"), ("Button", 1, "OK")]


def test_so_caixa_de_mensagem_e_fechada():
    assert janelas.e_caixa_de_mensagem("#32770", True, MSG)
    assert not janelas.e_caixa_de_mensagem("#32770", False, MSG)                        # invisível
    assert not janelas.e_caixa_de_mensagem("TQSWindow", True, MSG)                      # janela principal
    # janela de progresso (barra) e diálogo com campo (Salvar como) ficam abertos
    assert not janelas.e_caixa_de_mensagem("#32770", True, MSG + [("msctls_progress32", 3, "")])
    assert not janelas.e_caixa_de_mensagem("#32770", True, [("Edit", 5, "X.DAT"), ("Button", 1, "Salvar")])
    # texto e botão, mas sem o controle de texto da MessageBox (0xFFFF): diálogo próprio do programa
    assert not janelas.e_caixa_de_mensagem("#32770", True, [("Static", 7, "Processando"), ("Button", 2, "Cancelar")])


def test_so_programas_do_lote():
    exe_tqs = r"C:\TQSW\EXEC\X64\FCARPIL.EXE"
    assert janelas.e_do_lote(exe_tqs, 10, 99, criado_em=1000.5, inicio=1000.0)
    # TQS que o usuário abriu antes da rodada fica de fora
    assert not janelas.e_do_lote(exe_tqs, 10, 99, criado_em=900.0, inicio=1000.0)
    assert not janelas.e_do_lote(r"C:\Windows\notepad.exe", 10, 99, 1000.5, 1000.0)
    assert not janelas.e_do_lote(r"C:\Program Files\TQSWX\a.exe", 10, 99, 1000.5, 1000.0)
    # a API do TQS roda no Python da ponte: caixa do próprio processo também fecha
    assert janelas.e_do_lote(r"C:\Python313\python.exe", 99, 99, 0.0, 1000.0)


def test_linha_do_registro():
    linha = janelas.linha_do_registro(r"C:\TQSW\EXEC\X64\pesPLER.exe", " PESPLER ",
                                      ["Arquivo não\r\nencontrado:", "", "  X.DAT ", "OK"], "21:30:05")
    assert linha == "21:30:05 PESPLER.EXE | PESPLER | Arquivo não encontrado:; X.DAT; OK"


def test_vigia_fecha_registra_e_aperta_ok_se_a_caixa_continuar(monkeypatch, tmp_path):
    abertas = [(1, "#32770", r"C:\TQSW\EXEC\X64\FCARPIL.EXE", True, 7, 2e9, "FCARPIL", MSG, False),
               (2, "#32770", r"C:\Windows\explorer.exe", True, 8, 2e9, "Outro", MSG, False),
               (3, "#32770", r"C:\TQSW\EXEC\X64\GERPRJ.EXE", True, 9, 2e9, "Progresso",
                MSG + [("msctls_progress32", 3, "")], False)]
    fechadas, oks = [], []
    monkeypatch.setattr(janelas.sys, "platform", "win32")
    monkeypatch.setattr(janelas, "_janelas", lambda: abertas)
    monkeypatch.setattr(janelas, "_fechar", fechadas.append)
    monkeypatch.setattr(janelas, "_apertar_ok", oks.append)
    reg = tmp_path / "JANELAS-TQS.TXT"
    v = janelas.VigiaDeJanelas(reg, segundo_plano=False)
    novas = v.varrer()
    assert fechadas == [1] and len(novas) == 1 and "FCARPIL.EXE | FCARPIL | Arquivo não encontrado; OK" in novas[0]
    assert v.varrer() == [] and oks == [1]           # a caixa continuou: aperta o OK, sem registrar de novo
    assert len(reg.read_text(encoding="utf-8").splitlines()) == 1


def test_erro_do_windows_na_varredura_nao_derruba_o_lote(monkeypatch):
    def quebra():
        raise OSError("ArgumentError simulado")
    monkeypatch.setattr(janelas, "_janelas", quebra)
    monkeypatch.setattr(janelas.sys, "platform", "win32")
    v = janelas.VigiaDeJanelas(None, intervalo=0.01)
    with v:
        time.sleep(0.05)
    assert v.fechadas == [] and not v._fio.is_alive()


def test_vigia_apaga_o_registro_da_rodada_anterior_e_nao_faz_nada_fora_do_windows(monkeypatch, tmp_path):
    reg = tmp_path / "JANELAS-TQS.TXT"
    reg.write_text("rodada antiga\n", encoding="utf-8")
    monkeypatch.setattr(janelas.sys, "platform", "linux")
    with janelas.VigiaDeJanelas(reg) as v:
        assert v.varrer() == []
    assert not reg.exists() and v.fechadas == []


def test_processar_roda_o_lote_dentro_da_vigia(monkeypatch, tmp_path):
    ordem = []

    class Vigia:
        fechadas = ["21:00:00 FCARPIL.EXE | FCARPIL | Arquivo não encontrado"]

        def __init__(self, registro, segundo_plano=True):
            ordem.append(("vigia", Path(registro).name, segundo_plano))

        def __enter__(self):
            ordem.append("entra")
            return self

        def __exit__(self, *a):
            ordem.append("sai")

    class Job:
        def EnterTask(self, t):
            pass

        def Execute(self):
            ordem.append("executa")

    class TaskFolder:
        FOLDER_FRAMES = 0

        def __init__(self, *a):
            pass

    TQSExec = type("TQSExec", (), {"Job": Job, "TaskFolder": TaskFolder, "TaskGlobalProc": lambda **k: k})
    monkeypatch.setattr(janelas, "VigiaDeJanelas", Vigia)
    monkeypatch.chdir(tmp_path)
    assert mt.processar(TQSExec, "EST-X", str(tmp_path)) is None
    assert ordem == [("vigia", "JANELAS-TQS.TXT", True), "entra", "executa", "sai"]   # segundo plano por padrão
