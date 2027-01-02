"""Fila de mesclagem do CI (tools/ci/fila.py) e ambiente reaproveitado (tools/ci/venv_ci.py), 27/11/2026.

Oráculo: a regra escrita no cabeçalho de tools/ci/fila.py (pedido do Eng. Rodrigo: um PR por vez, com a main
atualizada antes do CI, por prioridade), conferida caso a caso com uma API falsa que registra cada ação.
"""
import importlib.util
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]


def _carregar(nome):
    spec = importlib.util.spec_from_file_location(nome, RAIZ / "tools" / "ci" / f"{nome}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


fila = _carregar("fila")
venv_ci = _carregar("venv_ci")


def _pr(n, sha, rotulos=("pronto",), draft=False, ref=None, base="main"):
    return {"number": n, "title": f"PR {n}", "draft": draft, "base": {"ref": base},
            "head": {"sha": sha, "ref": ref or f"ramo-{n}"}, "labels": [{"name": r} for r in rotulos]}


def _rodada(id_, conclusao, status="completed", criada="2026-11-27T10:00:00Z", titulo="testes", tentativa=1):
    return {"id": id_, "status": status, "conclusion": conclusao, "created_at": criada, "display_title": titulo,
            "run_attempt": tentativa}


class ApiFalsa:
    """Estado mínimo do GitHub: PRs, main, quantos commits cada sha está atrás da main e as rodadas por sha."""

    def __init__(self, prs, main="m1", atras=None, rodadas=None, em_curso=(), conflito=(), arquivos=None,
                 arquivos_main=frozenset({"comum.py"})):
        self.prs, self.main = {p["number"]: p for p in prs}, main
        self.atras = dict(atras or {})
        self.por_sha = dict(rodadas or {})
        self.em_curso, self.conflito = list(em_curso), set(conflito)
        self.acoes = []
        self.arquivos = dict(arquivos or {})  # arquivos de cada PR; padrão: todos mexem em comum.py
        self.arquivos_main = set(arquivos_main)  # o que a main ganhou depois da base dos ramos

    main_tem_fila = True

    def tem_arquivo(self, ref, caminho):
        return self.main_tem_fila

    def base_comum(self, main, sha):
        return "base"

    def arquivos_entre(self, base, topo):
        return set(self.arquivos_main)

    def arquivos_do_pr(self, n):
        return set(self.arquivos.get(n, {"comum.py"}))

    def sha_main(self):
        return self.main

    def prs_abertos(self):
        return list(self.prs.values())

    def pr(self, n):
        return self.prs[n]

    def atras_da_main(self, main, sha):
        return self.atras.get(sha, 0)

    def rodadas(self, head_sha=None, status=None):
        if status:
            return [r for r in self.em_curso if r["status"] == status]
        return self.por_sha.get(head_sha, [])

    def mesclar(self, n, sha, titulo):
        self.acoes.append(("mesclar", n, sha, titulo))
        del self.prs[n]
        self.main = f"m-{n}"
        self.atras = {s: 1 for s in self.atras} | {p["head"]["sha"]: 1 for p in self.prs.values()}

    def atualizar_ramo(self, n, sha):
        if n in self.conflito:
            raise fila.ErroApi(422, "merge conflict")
        if n in self.muda_workflow:
            raise fila.ErroApi(403, "refusing to allow a GitHub App to create or update workflow")
        self.acoes.append(("atualizar", n, sha))
        novo = sha + "+main"
        self.prs[n]["head"]["sha"] = novo
        self.atras[novo] = 0

    recusar_disparo = ()
    muda_workflow = ()
    falhas_por_rodada = {}

    def passos_que_falharam(self, run_id):
        return self.falhas_por_rodada.get(run_id, ["pytest (PR, sem os lentos)"])

    def refazer(self, run_id):
        self.acoes.append(("refazer", run_id))

    def disparar(self, ref, entradas):
        if ref in self.recusar_disparo:
            raise fila.ErroApi(422, "Unexpected inputs provided")
        self.acoes.append(("disparar", ref, entradas))

    def disparar_nucleo(self, ref):
        self.acoes.append(("nucleo", ref))

    def rotular(self, n, rotulo):
        self.acoes.append(("rotular", n, rotulo))

    def comentar(self, n, texto):
        self.acoes.append(("comentar", n))

    conflito_no_lote = ()
    trava_ocupada = False

    def travar(self, ramo, validade_s):
        if self.trava_ocupada:
            return False
        self.acoes.append(("travar", ramo))
        return True

    def destravar(self, ramo):
        self.acoes.append(("destravar", ramo))

    mesclados = ()
    contidos = ()                                   # pares (topo, baixo): o commit topo contém o baixo

    def contem(self, topo, baixo):
        return (topo, baixo) in self.contidos

    def fechar(self, n, texto):
        self.acoes.append(("fechar", n))
        del self.prs[n]

    def ramo_mesclado(self, ramo):
        return ramo in self.mesclados

    def mudar_base(self, n, base):
        self.acoes.append(("mudar_base", n, base))
        self.prs[n]["base"]["ref"] = base

    def mover_ramo(self, ramo, sha):
        self.acoes.append(("mover_ramo", ramo, sha))

    def juntar(self, ramo, sha, mensagem):
        if any(sha == self.prs[n]["head"]["sha"] for n in self.conflito_no_lote if n in self.prs):
            return False
        self.acoes.append(("juntar", ramo, sha))
        return True


@pytest.fixture(autouse=True)
def _um_na_vez_por_padrao(monkeypatch):
    # a maior parte dos casos confere a regra com 1 PR na vez; os de 3 juntos ajustam FILA_NA_VEZ
    monkeypatch.setenv("FILA_NA_VEZ", "1")
    monkeypatch.setenv("FILA_LOTE", "0")  # o lote tem testes próprios


def _avancar(api, **kw):
    return fila.avancar(api, log=fila.Relatorio(), pausa=0, **kw)


def test_so_entram_na_fila_prs_prontos_fora_de_rascunho_e_sem_conflito_com_prioridade_primeiro():
    prs = [_pr(7, "a"), _pr(3, "b", rotulos=()), _pr(9, "c", rotulos=("pronto", "prioridade")),
           _pr(4, "d", draft=True), _pr(5, "e", rotulos=("pronto", "fila-conflito")), _pr(2, "f")]
    assert [p["number"] for p in fila.na_fila(prs)] == [9, 2, 7]


@pytest.mark.parametrize("rodadas, esperado", [
    ([], "nenhum"),
    ([_rodada(1, "skipped")], "nenhum"),
    ([_rodada(1, None, status="in_progress")], "rodando"),
    ([_rodada(1, "failure", criada="2026-11-27T09:00:00Z"), _rodada(2, "success")], "verde"),
    ([_rodada(1, "success", criada="2026-11-27T09:00:00Z"), _rodada(2, "failure")], "vermelho"),
    ([_rodada(1, "success", criada="2026-11-27T09:00:00Z"), _rodada(2, "cancelled")], "verde"),
])
def test_estado_do_ci_vale_a_rodada_mais_recente_nao_pulada_nem_cancelada(rodadas, esperado):
    assert fila.estado_do_ci(rodadas) == esperado


def test_estado_do_ci_ignora_rodada_retida_a_espera_de_aprovacao():
    # o update-branch do bot cria um pull_request «action_required» que nunca roda
    assert fila.estado_do_ci([_rodada(1, "action_required")]) == "nenhum"
    assert fila.estado_do_ci([_rodada(1, "success", criada="2026-11-27T09:00:00Z"),
                              _rodada(2, "action_required")]) == "verde"


def test_relatorio_nao_quebra_em_console_cp1252(monkeypatch):
    import io
    saida = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    monkeypatch.setattr(sys, "stdout", saida)
    api = ApiFalsa([_pr(10, "s10")], atras={"s10": 1})
    fila.avancar(api, log=fila.Relatorio(), pausa=0)
    assert ("disparar", "ramo-10", {"escopo": "pr", "pr": "10"}) in api.acoes


def test_estado_do_ci_ignora_a_propria_rodada_em_andamento():
    assert fila.estado_do_ci([_rodada(5, None, status="in_progress")], ignorar_id=5) == "nenhum"


def test_pr_verde_que_ja_contem_a_main_e_mesclado_e_a_main_roda_so_os_lentos():
    api = ApiFalsa([_pr(10, "s10")])
    _avancar(api, verde=(10, "s10"), rodada_atual=99)
    assert api.acoes[0] == ("mesclar", 10, "s10", "PR 10")
    assert ("disparar", "main", {"escopo": "lentos"}) in api.acoes


def test_mescla_dispara_o_nucleo_na_main_uma_vez():
    """22/12/2026: a roda do núcleo do app (versão «nucleo-windows») sai logo depois da mescla, não só pelo agendamento
    do GitHub, que atrasa horas; o workflow só compila se a árvore de nucleo/ mudou."""
    api = ApiFalsa([_pr(10, "s10")])
    _avancar(api, verde=(10, "s10"), rodada_atual=99)
    assert _tipos(api, "nucleo") == [("nucleo", "main")]
    assert api.acoes.index(("nucleo", "main")) > api.acoes.index(("mesclar", 10, "s10", "PR 10"))


def test_pr_verde_atras_da_main_nao_mescla_traz_a_main_e_entra_na_vez():
    api = ApiFalsa([_pr(10, "s10")], atras={"s10": 2})
    _avancar(api, verde=(10, "s10"), rodada_atual=99)
    assert not [a for a in api.acoes if a[0] == "mesclar"]
    assert api.acoes == [("atualizar", 10, "s10"), ("disparar", "ramo-10", {"escopo": "pr", "pr": "10"})]


def test_um_pr_por_vez_apos_mesclar_so_o_proximo_da_fila_entra_na_vez():
    api = ApiFalsa([_pr(10, "s10"), _pr(11, "s11"), _pr(12, "s12", rotulos=("pronto", "prioridade"))],
                   rodadas={"s11": [_rodada(1, "success")], "s12": [_rodada(2, "success")]})
    _avancar(api, verde=(10, "s10"), rodada_atual=99)
    disparos_pr = [a for a in api.acoes if a[0] == "disparar" and a[1] != "main"]
    # 10 mesclou; 11 e 12 ficaram atrás da main nova; só o prioritário (12) entra na vez
    assert api.acoes[0][:2] == ("mesclar", 10)
    assert disparos_pr == [("disparar", "ramo-12", {"escopo": "pr", "pr": "12"})]
    assert ("atualizar", 11, "s11") not in api.acoes


def test_com_um_pr_ja_na_vez_a_fila_so_espera():
    na_vez = _rodada(50, None, status="in_progress", titulo="fila PR #11")
    api = ApiFalsa([_pr(10, "s10")], atras={"s10": 1}, rodadas={"s10": [_rodada(1, "success")]}, em_curso=[na_vez])
    _avancar(api, rodada_atual=99)
    assert api.acoes == []


def test_a_rodada_da_vez_nao_bloqueia_a_si_mesma():
    na_vez = _rodada(50, None, status="in_progress", titulo="fila PR #10")
    api = ApiFalsa([_pr(10, "s10")], em_curso=[na_vez])
    _avancar(api, verde=(10, "s10"), rodada_atual=50)
    assert api.acoes[0][:2] == ("mesclar", 10)


def test_pr_vermelho_com_a_main_atual_espera_a_correcao_da_frente():
    api = ApiFalsa([_pr(10, "s10")], rodadas={"s10": [_rodada(1, "failure")]})
    _avancar(api)
    assert api.acoes == []


def test_pr_vermelho_atras_da_main_e_testado_de_novo_com_a_main_atual():
    api = ApiFalsa([_pr(10, "s10")], atras={"s10": 3}, rodadas={"s10": [_rodada(1, "failure")]})
    _avancar(api)
    assert api.acoes == [("atualizar", 10, "s10"), ("disparar", "ramo-10", {"escopo": "pr", "pr": "10"})]


def test_pr_com_ci_em_andamento_fica_e_o_proximo_entra_na_vez():
    api = ApiFalsa([_pr(10, "s10"), _pr(11, "s11")], atras={"s11": 1},
                   rodadas={"s10": [_rodada(1, None, status="in_progress")], "s11": [_rodada(2, "success")]})
    _avancar(api)
    assert api.acoes == [("atualizar", 11, "s11"), ("disparar", "ramo-11", {"escopo": "pr", "pr": "11"})]


def test_conflito_com_a_main_rotula_comenta_e_passa_ao_proximo():
    api = ApiFalsa([_pr(10, "s10"), _pr(11, "s11")], atras={"s10": 1, "s11": 1},
                   rodadas={"s10": [_rodada(1, "success")], "s11": [_rodada(2, "success")]}, conflito={10})
    _avancar(api)
    assert api.acoes[:2] == [("rotular", 10, "fila-conflito"), ("comentar", 10)]
    assert api.acoes[2:] == [("atualizar", 11, "s11"), ("disparar", "ramo-11", {"escopo": "pr", "pr": "11"})]


def test_422_com_o_ramo_ja_mudado_nao_e_conflito():
    # 24/12/2026: a fila trouxe a main para o #2135 e a volta seguinte, com o head velho, recebeu 422 do update-branch
    # (expected_head_sha) e pôs `fila-conflito` sem conflito nenhum
    api = ApiFalsa([_pr(10, "s10"), _pr(11, "s11")], atras={"s10": 1, "s11": 1},
                   rodadas={"s10": [_rodada(1, "success")], "s11": [_rodada(2, "success")]}, conflito={10})
    lido = api.pr

    def pr_relido(n):
        p = lido(n)
        return p | {"head": p["head"] | {"sha": "s10+main"}} if n == 10 else p

    api.pr = pr_relido
    _avancar(api)
    assert not [a for a in api.acoes if a[0] in ("rotular", "comentar")]
    assert ("atualizar", 11, "s11") in api.acoes


def test_422_com_o_pr_mesclavel_nao_e_conflito():
    api = ApiFalsa([_pr(10, "s10")], atras={"s10": 1}, rodadas={"s10": [_rodada(1, "success")]}, conflito={10})
    api.prs[10]["mergeable"] = True
    _avancar(api)
    assert not [a for a in api.acoes if a[0] in ("rotular", "comentar")]


def test_ramo_que_muda_workflow_nao_derruba_a_fila_e_os_seguintes_seguem():
    # 12/12/2026: o 403 do update-branch no #1464 (muda testes.yml) derrubava a fila em toda rodada e os PRs depois
    # dele na vez nunca recebiam o rótulo de conflito
    api = ApiFalsa([_pr(10, "s10"), _pr(11, "s11")], atras={"s10": 1, "s11": 1},
                   rodadas={"s10": [_rodada(1, "success")], "s11": [_rodada(2, "success")]}, conflito={11})
    api.muda_workflow = {10}
    _avancar(api)
    assert api.acoes == [("rotular", 11, "fila-conflito"), ("comentar", 11)]


def test_pr_sem_ci_e_em_dia_com_a_main_so_dispara_o_ci():
    api = ApiFalsa([_pr(10, "s10")])
    _avancar(api)
    assert api.acoes == [("disparar", "ramo-10", {"escopo": "pr", "pr": "10"})]


def test_fila_vazia_nao_faz_nada():
    api = ApiFalsa([_pr(10, "s10", rotulos=())])
    _avancar(api, verde=(10, "s10"))
    assert api.acoes == []


def test_verde_de_um_sha_antigo_nao_mescla_o_commit_novo():
    # a frente deu push enquanto o CI rodava: o verde é do sha antigo e o novo ainda não tem CI concluído
    api = ApiFalsa([_pr(10, "novo")], rodadas={"novo": [_rodada(1, None, status="in_progress")]})
    _avancar(api, verde=(10, "velho"))
    assert api.acoes == []


def test_ambiente_do_ci_muda_de_chave_quando_um_requisito_muda(tmp_path):
    (tmp_path / "requirements.txt").write_text("numpy==2.0\n")
    (tmp_path / "requirements-dev.txt").write_text("-r requirements.txt\npytest\n")
    a = venv_ci.chave_do_ambiente(tmp_path, versao="3.13.1")
    assert a == venv_ci.chave_do_ambiente(tmp_path, versao="3.13.1")
    assert a != venv_ci.chave_do_ambiente(tmp_path, versao="3.13.2")
    (tmp_path / "requirements-dev.txt").write_text("-r requirements.txt\npytest\npytest-xdist\n")
    assert a != venv_ci.chave_do_ambiente(tmp_path, versao="3.13.1")


def test_ambiente_pronto_e_reaproveitado_e_os_de_chaves_antigas_sao_apagados(tmp_path, monkeypatch):
    raiz = tmp_path / "repo"
    raiz.mkdir()
    (raiz / "requirements.txt").write_text("")
    (raiz / "requirements-dev.txt").write_text("")
    base = tmp_path / "cache"
    chave = venv_ci.chave_do_ambiente(raiz)
    (base / chave).mkdir(parents=True)
    (base / chave / "pronto.txt").write_text(chave)
    (base / "velha").mkdir()
    chamadas = []
    monkeypatch.setattr(venv_ci.subprocess, "run", lambda *a, **k: chamadas.append(a))
    py = venv_ci.preparar(base, raiz)
    assert chamadas == []  # nada recriado nem reinstalado
    assert py == venv_ci.python_do_ambiente(base / chave)
    assert not (base / "velha").exists()


def test_ramo_que_recusa_o_disparo_nao_trava_a_fila():
    # ramo com o testes.yml de antes da fila (sem entradas): o GitHub recusa o disparo e a fila passa ao próximo
    api = ApiFalsa([_pr(10, "s10"), _pr(11, "s11")])
    api.recusar_disparo = ("ramo-10",)
    _avancar(api)
    assert api.acoes == [("disparar", "ramo-11", {"escopo": "pr", "pr": "11"})]


def test_antes_de_a_fila_chegar_a_main_so_o_pr_do_job_pode_mesclar():
    api = ApiFalsa([_pr(10, "s10"), _pr(11, "s11")], atras={"s11": 1}, rodadas={"s11": [_rodada(1, "success")]})
    api.main_tem_fila = False
    _avancar(api)
    assert api.acoes == []
    _avancar(api, verde=(11, "s11"))
    assert api.acoes == []  # 11 está atrás da main: não mescla e nada é trazido para o ramo



def test_padrao_sao_3_prs_na_vez(monkeypatch):
    monkeypatch.delenv("FILA_NA_VEZ")
    assert fila.na_vez_ao_mesmo_tempo() == 3


def test_tres_na_vez_ao_mesmo_tempo(monkeypatch):
    monkeypatch.setenv("FILA_NA_VEZ", "3")
    prs = [_pr(n, f"s{n}") for n in (10, 11, 12, 13)]
    api = ApiFalsa(prs, atras={f"s{n}": 1 for n in (10, 11, 12, 13)},
                   rodadas={f"s{n}": [_rodada(n, "success")] for n in (10, 11, 12, 13)})
    _avancar(api)
    disparos = [a[2]["pr"] for a in api.acoes if a[0] == "disparar"]
    assert disparos == ["10", "11", "12"]


def test_vez_com_dois_em_curso_so_completa_a_terceira_vaga(monkeypatch):
    monkeypatch.setenv("FILA_NA_VEZ", "3")
    em_curso = [_rodada(50, None, status="in_progress", titulo="fila PR #20"),
                _rodada(51, None, status="queued", titulo="fila PR #21")]
    api = ApiFalsa([_pr(10, "s10"), _pr(11, "s11")], atras={"s10": 1, "s11": 1},
                   rodadas={"s10": [_rodada(1, "success")], "s11": [_rodada(2, "success")]}, em_curso=em_curso)
    _avancar(api)
    assert [a[2]["pr"] for a in api.acoes if a[0] == "disparar"] == ["10"]


def test_verde_atras_da_main_sem_arquivo_em_comum_e_mesclado_sem_nova_rodada():
    # 11 estava na vez junto com o 10; o 10 entrou e só mexeu em outro arquivo
    api = ApiFalsa([_pr(11, "s11")], atras={"s11": 1}, arquivos={11: {"b.py"}}, arquivos_main={"a.py"})
    _avancar(api, verde=(11, "s11"))
    assert api.acoes[0] == ("mesclar", 11, "s11", "PR 11")


def test_verde_atras_da_main_com_arquivo_em_comum_volta_para_a_vez():
    api = ApiFalsa([_pr(11, "s11")], atras={"s11": 1}, arquivos={11: {"a.py"}}, arquivos_main={"a.py"})
    _avancar(api, verde=(11, "s11"))
    assert api.acoes == [("atualizar", 11, "s11"), ("disparar", "ramo-11", {"escopo": "pr", "pr": "11"})]


def test_verde_muito_atras_da_main_volta_para_a_vez_mesmo_sem_arquivo_em_comum():
    api = ApiFalsa([_pr(11, "s11")], atras={"s11": fila.MAX_ATRAS + 1}, arquivos={11: {"b.py"}},
                   arquivos_main={"a.py"})
    _avancar(api, verde=(11, "s11"))
    assert not [a for a in api.acoes if a[0] == "mesclar"]


def test_comparacao_cortada_nao_conta_como_sem_interseccao():
    api = ApiFalsa([_pr(11, "s11")], atras={"s11": 1}, arquivos={11: {"b.py"}})
    api.arquivos_entre = lambda base, topo: None
    _avancar(api, verde=(11, "s11"))
    assert not [a for a in api.acoes if a[0] == "mesclar"]



def test_ci_que_caiu_com_o_runner_e_refeito_uma_vez():
    # 27/11: os runners do DESKTOP-ROD caíram juntos; a rodada falhou sem nenhum passo de teste vermelho
    api = ApiFalsa([_pr(10, "s10")], rodadas={"s10": [_rodada(77, "failure")]})
    api.falhas_por_rodada = {77: []}
    _avancar(api)
    assert api.acoes == [("refazer", 77)]


def test_ci_que_caiu_com_o_runner_pela_segunda_vez_nao_e_refeito_de_novo():
    api = ApiFalsa([_pr(10, "s10")], rodadas={"s10": [_rodada(77, "failure", tentativa=2)]})
    api.falhas_por_rodada = {77: ["Set up job"]}
    _avancar(api)
    assert api.acoes == []


def test_falha_de_teste_nao_e_refeita():
    api = ApiFalsa([_pr(10, "s10")], rodadas={"s10": [_rodada(77, "failure")]})
    _avancar(api)
    assert api.acoes == []



def test_documentacao_em_comum_nao_segura_a_entrada():
    api = ApiFalsa([_pr(11, "s11")], atras={"s11": 1}, arquivos={11: {"b.py", "docs/ROADMAP.md"}},
                   arquivos_main={"a.py", "docs/ROADMAP.md", "README.md"})
    _avancar(api, verde=(11, "s11"))
    assert api.acoes[0] == ("mesclar", 11, "s11", "PR 11")


def test_partes_do_ci_cobrem_cada_teste_uma_vez():
    """CI no Linux em partes paralelas (27/11/2026): cada teste cai em exatamente uma parte, sempre a mesma."""
    from tests.conftest import parte_do_teste
    nomes = [f"tests/test_x{i}.py::test_{j}" for i in range(50) for j in range(20)]
    partes = [parte_do_teste(n, 4) for n in nomes]
    assert set(partes) == {0, 1, 2, 3}
    assert partes == [parte_do_teste(n, 4) for n in nomes]
    assert min(partes.count(p) for p in range(4)) > 0.2 * len(nomes)  # nenhuma parte fica quase vazia


def test_pr_vai_para_o_predator_se_ha_runner_livre_senao_para_o_linux():
    """tools/ci/onde.py (27/11/2026): o Linux pago só entra quando os runners do Predator estão todos ocupados."""
    from tools.ci.onde import escolher, jobs_no_predator
    rodadas = [{"id": 1}, {"id": 2}, {"id": 3}, {"id": 9}]
    jobs = {
        1: [{"status": "in_progress", "labels": ["self-hosted", "Windows", "X64"]}],
        2: [{"status": "queued", "labels": ["self-hosted", "Windows", "X64"]},
            {"status": "completed", "labels": ["self-hosted", "Windows", "X64"]}],
        3: [{"status": "in_progress", "labels": ["ubuntu-latest"]}],  # parte no Linux não ocupa o Predator
        9: [{"status": "queued", "labels": ["self-hosted", "Windows", "X64"]}],  # a própria rodada não conta
    }
    ocupados = jobs_no_predator(rodadas, jobs.__getitem__, ignorar_id=9)
    assert ocupados == 2
    assert escolher(ocupados, 2) == "linux"
    assert escolher(1, 2) == "windows"
    assert escolher(0, 2) == "windows"



# --- lote (27/11/2026, Eng. Rodrigo: «agrupar vários PRs e rodar os testes uma única vez») -------------------------
@pytest.fixture
def lote(monkeypatch):
    monkeypatch.setenv("FILA_LOTE", "1")


def _tipos(api, tipo):
    return [a for a in api.acoes if a[0] == tipo]


def test_lote_texto_de_ida_e_volta():
    membros = [(623, "e51ab477c0de99"), (638, "0d7d7c54aaaa11")]
    assert fila.texto_do_lote(membros) == "#623@e51ab477c0de,#638@0d7d7c54aaaa"
    assert fila.ler_lote("#623@e51ab477c0de,#638@0d7d7c54aaaa") == [(623, "e51ab477c0de"), (638, "0d7d7c54aaaa")]
    assert fila.ler_lote("") == [] and fila.ler_lote("lixo") == []


def test_prs_atras_da_main_vao_juntos_num_lote_sem_mexer_nos_ramos(lote):
    api = ApiFalsa([_pr(1, "a"), _pr(2, "b"), _pr(3, "c")], atras={"a": 2, "b": 3, "c": 1},
                   rodadas={"a": [_rodada(10, "success")], "c": [_rodada(11, "failure")]})
    _avancar(api)
    assert _tipos(api, "mover_ramo") == [("mover_ramo", "fila/lote", "m1")]
    assert [a[2] for a in _tipos(api, "juntar")] == ["a", "b", "c"]
    assert _tipos(api, "disparar") == [("disparar", "fila/lote", {"escopo": "pr", "lote": "#1@a,#2@b,#3@c"})]
    assert not _tipos(api, "atualizar")                      # os ramos das frentes não são tocados


def test_lote_verde_mescla_todos_na_ordem_e_dispara_os_lentos_uma_vez(lote):
    api = ApiFalsa([_pr(1, "a"), _pr(2, "b"), _pr(3, "c")], atras={"a": 2, "b": 3, "c": 1})
    _avancar(api, lote_verde=[(1, "a"), (2, "b"), (3, "c")])
    assert [a[1] for a in _tipos(api, "mesclar")] == [1, 2, 3]
    assert _tipos(api, "disparar").count(("disparar", "main", {"escopo": "lentos"})) == 1


def test_lote_verde_nao_mescla_quem_mudou_de_commit(lote):
    api = ApiFalsa([_pr(1, "a"), _pr(2, "x9")], atras={"a": 2, "x9": 0})
    _avancar(api, lote_verde=[(1, "a"), (2, "b")])
    assert [a[1] for a in _tipos(api, "mesclar")] == [1]


def test_conflito_ao_entrar_no_lote_segue_um_a_um_e_e_rotulado(lote):
    api = ApiFalsa([_pr(1, "a"), _pr(2, "b"), _pr(3, "c")], atras={"a": 2, "b": 3, "c": 1}, conflito={3})
    api.conflito_no_lote = (3,)
    _avancar(api)
    assert _tipos(api, "disparar")[0][2]["lote"] == "#1@a,#2@b"
    assert ("rotular", 3, fila.ROTULO_CONFLITO) in api.acoes   # o um a um traz a main e acha o conflito


def test_lote_vermelho_os_membros_seguem_um_a_um(lote):
    vermelho = _rodada(50, "failure", titulo="fila lote #1@a,#2@b")
    api = ApiFalsa([_pr(1, "a"), _pr(2, "b")], atras={"a": 2, "b": 3}, em_curso=[vermelho])
    _avancar(api)
    assert not _tipos(api, "juntar")
    assert ("atualizar", 1, "a") in api.acoes                 # um a um: main trazida e CI do PR disparado
    assert ("disparar", "ramo-1", {"escopo": "pr", "pr": "1"}) in api.acoes


def test_lote_em_curso_os_novos_esperam_o_proximo(lote):
    rodando = _rodada(60, None, status="in_progress", titulo="fila lote #1@a,#2@b")
    api = ApiFalsa([_pr(1, "a"), _pr(2, "b"), _pr(3, "c"), _pr(4, "d")], atras={"c": 1, "d": 1}, em_curso=[rodando],
                   rodadas={"a": [], "b": []})
    _avancar(api)
    assert not _tipos(api, "juntar") and not _tipos(api, "atualizar") and not _tipos(api, "disparar")


def test_um_so_candidato_segue_um_a_um(lote):
    api = ApiFalsa([_pr(1, "a")], atras={"a": 2})
    _avancar(api)
    assert not _tipos(api, "juntar") and ("atualizar", 1, "a") in api.acoes


def test_seriais_rodam_um_arquivo_por_processo():
    """tools/ci/serial.py (27/11/2026): o que um arquivo serial deixa para o coletor de lixo não derruba o outro."""
    from tools.ci.serial import arquivos_coletados
    q = "tests/test_b.py::test_1\ntests/test_a.py::test_2[x]\ntests/test_b.py::test_3\n\n3 tests collected in 0.1s\n"
    assert arquivos_coletados(q) == ["tests/test_b.py", "tests/test_a.py"]
    qq = "tests/test_editor.py: 14\ntests/test_mcp_m2b.py: 14\n\n28/9000 tests collected (8972 deselected) in 7s\n"
    assert arquivos_coletados(qq) == ["tests/test_editor.py", "tests/test_mcp_m2b.py"]


def test_serial_separa_processos_dos_argumentos_do_pytest():
    """tools/ci/serial.py --processos N (30/12/2026): o N não vai ao pytest; sem ele, um arquivo de cada vez."""
    from tools.ci.serial import separar_processos
    assert separar_processos(["-q", "--processos", "2", "-m", "lento"]) == (2, ["-q", "-m", "lento"])
    assert separar_processos(["--processos=3", "-q"]) == (3, ["-q"])
    assert separar_processos(["-q", "-m", "serial"]) == (1, ["-q", "-m", "serial"])
    assert separar_processos(["--processos", "0"]) == (1, [])


def test_serial_com_processos_roda_cada_arquivo_no_seu_processo(tmp_path):
    """Oráculo: três arquivos que gravam o PID do processo; com --processos 2 saem três PIDs diferentes, nenhum igual
    ao do serial.py, e o código de saída é o pior (um arquivo reprova)."""
    import subprocess
    import sys
    raiz = Path(__file__).resolve().parents[1]
    (tmp_path / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    for nome, ok in (("a", True), ("b", True), ("c", False)):
        (tmp_path / f"test_{nome}.py").write_text(
            "import os\n"
            f"def test_pid(tmp_path):\n    open(r'{tmp_path}/pid_{nome}', 'w').write(str(os.getpid()))\n"
            "    (tmp_path / 'x').write_text('1')\n"
            f"    assert {ok}\n", encoding="utf-8")
    r = subprocess.run([sys.executable, str(raiz / "tools" / "ci" / "serial.py"), "--processos", "2", "-q",
                        "-p", "no:cacheprovider", f"--basetemp={tmp_path / 'bt'}"], cwd=tmp_path, capture_output=True, text=True,
                       timeout=120, check=False)
    pids = {(tmp_path / f"pid_{n}").read_text() for n in "abc"}
    assert len(pids) == 3, r.stdout
    assert r.returncode == 1, r.stdout
    assert "3 arquivos, 2 processos ao mesmo tempo" in r.stdout
    assert r.stdout.count("(processo próprio,") == 3
    assert r.stdout.count("1 passed") == 2 and r.stdout.count("1 failed") == 1    # cada arquivo só com o seu teste
    assert len(list((tmp_path / "bt").iterdir())) == 3            # um --basetemp por arquivo: um não apaga o do outro


def test_com_lote_a_rodada_do_evento_do_pr_nao_conta_como_verde(lote):
    """28/11/2026: com o lote, o evento do PR só chama a fila (não testa); essa rodada «verde» não mescla o PR."""
    so_fila = dict(_rodada(70, "success"), event="pull_request")
    api = ApiFalsa([_pr(1, "a"), _pr(2, "b")], atras={"a": 0, "b": 0}, rodadas={"a": [so_fila], "b": [so_fila]})
    _avancar(api)
    assert not _tipos(api, "mesclar")
    assert _tipos(api, "disparar")[0][2]["lote"] == "#1@a,#2@b"


def test_workflow_compara_fila_lote_por_format():
    """Variável que não existe vale null, e null == '0' é verdadeiro nas expressões do Actions (os dois viram número).

    Comparar vars.FILA_LOTE direto religava a suíte em cada PR e desligava o fila-pr (28/11/2026)."""
    import re
    texto = (Path(__file__).resolve().parents[1] / ".github" / "workflows" / "testes.yml").read_text(encoding="utf-8")
    assert not re.search(r"(?<!')vars\.FILA_LOTE\s*[!=]=", texto)
    assert texto.count("format('{0}', vars.FILA_LOTE)") == 4   # onde, pytest, pré-teste e fila-pr


def test_lote_que_acabou_de_falhar_nao_volta_ao_lote_seguinte(lote):
    """28/11/2026: a fila roda dentro da rodada do lote, ainda em curso; sem --lote-vermelho os mesmos commits voltavam
    ao lote seguinte, que falhava de novo pelo mesmo motivo."""
    atual = _rodada(70, None, status="in_progress", titulo="fila lote #1@a,#2@b")
    api = ApiFalsa([_pr(1, "a"), _pr(2, "b"), _pr(3, "c"), _pr(4, "d")], atras={"a": 1, "b": 1, "c": 1, "d": 1},
                   em_curso=[atual])
    _avancar(api, rodada_atual=70, lote_vermelho=fila.ler_lote("#1@a,#2@b"))
    assert _tipos(api, "disparar")[0][2]["lote"] == "#3@c,#4@d"    # só os de fora do lote vermelho vão juntos
    assert ("atualizar", 1, "a") in api.acoes                       # os do lote vermelho seguem um a um


def test_lote_disparado_por_outra_fila_durante_o_laco_nao_e_disparado_de_novo(lote):
    """29/11/2026: duas filas quase juntas (02h21 UTC) dispararam o mesmo lote duas vezes; a segunda rodada ficou 40 min
    num runner e a fila parou com «lote em curso». A conferência é refeita logo antes de montar o lote."""
    class ApiComOutraFila(ApiFalsa):
        def atras_da_main(self, main, sha):
            if not self.em_curso:                        # outra fila dispara o lote enquanto esta percorre os PRs
                self.em_curso.append(_rodada(80, None, status="queued", titulo="fila lote #1@a,#2@b"))
            return super().atras_da_main(main, sha)
    api = ApiComOutraFila([_pr(1, "a"), _pr(2, "b")], atras={"a": 1, "b": 1})
    _avancar(api)
    assert not [a for a in _tipos(api, "disparar") if "lote" in a[2]]


def test_verde_um_a_um_entra_mesmo_depois_de_um_lote_mesclado():
    """28/11/2026: o #696 passou um a um, mas um lote de 7 PRs tinha entrado na main; com MAX_ATRAS = 5 ele voltava
    para a vez e nunca mesclava. Sem arquivo em comum, um lote inteiro na frente não segura o verde."""
    api = ApiFalsa([_pr(11, "s11")], atras={"s11": 13}, arquivos={11: {"b.py"}}, arquivos_main={"a.py"})
    _avancar(api, verde=(11, "s11"))
    assert api.acoes[0] == ("mesclar", 11, "s11", "PR 11")


def test_lote_pendente_na_concorrencia_conta_como_em_curso(lote):
    """29/11/2026, 16h23–16h27 UTC: três filas terminaram quase juntas e cada uma disparou um lote. O primeiro ficou
    «pending» (esperando o grupo de concorrência do ramo fila/lote), e a busca só olhava «queued» e «in_progress»."""
    api = ApiFalsa([_pr(1, "a"), _pr(2, "b")], atras={"a": 1, "b": 1},
                   em_curso=[_rodada(81, None, status="pending", titulo="fila lote #3@c,#4@d")])
    _avancar(api)
    assert not [a for a in _tipos(api, "disparar") if "lote" in a[2]]


def test_pr_na_vez_pendente_conta_nas_vagas():
    api = ApiFalsa([], em_curso=[_rodada(82, None, status="pending", titulo="fila PR #5")])
    assert fila.rodadas_da_fila_em_curso(api, None) == 1


def test_pr_de_fork_nunca_roda_nos_runners_do_escritorio():
    """Repositório público (decisão do Eng. Rodrigo, 30/11/2026): todo job self-hosted de um workflow que reage a
    pull_request só roda se o PR vem de um ramo deste repositório (PR de fork fica de fora)."""
    import re
    pasta = Path(__file__).resolve().parents[1] / ".github" / "workflows"
    guarda = "github.event.pull_request.head.repo.full_name == github.repository"
    for wf in sorted(pasta.glob("*.yml")):
        texto = wf.read_text(encoding="utf-8")
        assert "pull_request_target" not in texto, wf.name
        if not re.search(r"^\s+pull_request:", texto, re.M):
            continue
        jobs = re.split(r"\n(?=  [A-Za-z0-9_-]+:\n)", texto.split("\njobs:\n", 1)[1])
        for job in jobs:
            if "self-hosted" in job:
                assert guarda in job, f"{wf.name}: {job.splitlines()[0].strip()}"


def test_pr_de_fork_nao_entra_na_fila():
    deste = _pr(1, "a")
    deste["head"]["repo"] = {"full_name": "dono/estructo"}
    deste["base"]["repo"] = {"full_name": "dono/estructo"}
    fork = _pr(2, "b")
    fork["head"]["repo"] = {"full_name": "outro/estructo"}
    fork["base"]["repo"] = {"full_name": "dono/estructo"}
    assert [p["number"] for p in fila.na_fila([deste, fork])] == [1]


# --- falhas do lote (30/11/2026, «acelerar o CI»: o um a um depois de um lote vermelho custava uma suíte por membro) --
def _junit(tmp_path, casos):
    """JUnit mínimo do pytest: casos = [(classname, name, "failure"|"error"|None)]."""
    linhas = ['<?xml version="1.0"?><testsuites><testsuite name="pytest">']
    for classe, nome, tipo in casos:
        filho = f"<{tipo} message='x'/>" if tipo else ""
        linhas.append(f'<testcase classname="{classe}" name="{nome}">{filho}</testcase>')
    linhas.append("</testsuite></testsuites>")
    p = tmp_path / "junit.xml"
    p.write_text("".join(linhas), encoding="utf-8")
    return p


def test_arquivos_que_falharam_pelo_junit(tmp_path):
    (tmp_path / "tests" / "sub").mkdir(parents=True)
    for nome in ("tests/test_a.py", "tests/sub/test_b.py", "tests/test_c.py"):
        (tmp_path / nome).write_text("", encoding="utf-8")
    j = _junit(tmp_path, [("tests.test_a", "test_1", "failure"), ("tests.sub.test_b.TestX", "test_2", "error"),
                          ("tests.test_a", "test_3", "failure"), ("tests.test_c", "test_4", None),
                          ("", "tests/test_c.py", "error")])
    assert fila.arquivos_que_falharam(j, tmp_path) == ["tests/test_a.py", "tests/sub/test_b.py", "tests/test_c.py"]


def test_sem_lista_confiavel_das_falhas_nao_ha_bissecao(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_a.py").write_text("", encoding="utf-8")
    assert fila.arquivos_que_falharam(tmp_path / "nao_existe.xml", tmp_path) is None
    assert fila.arquivos_que_falharam(_junit(tmp_path, [("tests.test_a", "t", None)]), tmp_path) is None
    assert fila.arquivos_que_falharam(_junit(tmp_path, [("tests.sumiu", "t", "failure")]), tmp_path) is None
    muitos = [(f"tests.t{i}", "t", "failure") for i in range(fila.MAX_ARQUIVOS_FALHAS + 1)]
    for i in range(fila.MAX_ARQUIVOS_FALHAS + 1):
        (tmp_path / "tests" / f"t{i}.py").write_text("", encoding="utf-8")
    assert fila.arquivos_que_falharam(_junit(tmp_path, muitos), tmp_path) is None


def test_junit_das_partes_numa_pasta(tmp_path):
    (tmp_path / "tests").mkdir()
    for nome in ("test_a.py", "test_b.py"):
        (tmp_path / "tests" / nome).write_text("", encoding="utf-8")
    pasta = tmp_path / "junit"
    for i, nome in enumerate(("test_a", "test_b")):
        (pasta / f"junit-{i}").mkdir(parents=True)
        _junit(tmp_path, [(f"tests.{nome}", "t", "failure")]).replace(pasta / f"junit-{i}" / "junit-pr.xml")
    assert fila.arquivos_que_falharam(pasta, tmp_path) == ["tests/test_a.py", "tests/test_b.py"]


class ApiComFalhas(ApiFalsa):
    """Rodadas sem filtro (as das falhas) em `recentes`."""

    def __init__(self, *a, recentes=(), **kw):
        super().__init__(*a, **kw)
        self.recentes = list(recentes)

    def rodadas(self, head_sha=None, status=None):
        if head_sha is None and status is None:
            return list(self.recentes)
        return super().rodadas(head_sha, status)


def test_lote_vermelho_roda_so_as_falhas_em_cada_membro_com_a_main(lote):
    atual = _rodada(70, None, status="in_progress", titulo="fila lote #1@a,#2@b")
    api = ApiComFalhas([_pr(1, "a"), _pr(2, "b")], atras={"a": 1, "b": 1}, em_curso=[atual])
    _avancar(api, rodada_atual=70, lote_vermelho=fila.ler_lote("#1@a,#2@b"),
             falhas_do_lote=["tests/test_x.py", "tests/test_y.py"])
    assert ("mover_ramo", "fila/falhas-1", "m1") in api.acoes and ("juntar", "fila/falhas-1", "a") in api.acoes
    assert ("disparar", "fila/falhas-2", {"escopo": "falhas", "falhas": "#2@b",
                                          "testes": "tests/test_x.py,tests/test_y.py"}) in api.acoes
    assert not _tipos(api, "atualizar")                     # nenhum um a um com a suíte inteira
    assert all(a[2].get("escopo") == "falhas" for a in _tipos(api, "disparar"))


def test_sem_a_lista_das_falhas_o_lote_vermelho_segue_um_a_um(lote):
    atual = _rodada(70, None, status="in_progress", titulo="fila lote #1@a,#2@b")
    api = ApiComFalhas([_pr(1, "a"), _pr(2, "b")], atras={"a": 1, "b": 1}, em_curso=[atual])
    _avancar(api, rodada_atual=70, lote_vermelho=fila.ler_lote("#1@a,#2@b"), falhas_do_lote=None)
    assert ("atualizar", 1, "a") in api.acoes
    assert not any(a[1].startswith("fila/falhas-") for a in _tipos(api, "disparar"))


def test_ramo_antigo_sem_o_escopo_falhas_segue_um_a_um(lote):
    atual = _rodada(70, None, status="in_progress", titulo="fila lote #1@a,#2@b")
    api = ApiComFalhas([_pr(1, "a"), _pr(2, "b")], atras={"a": 1, "b": 1}, em_curso=[atual])
    api.recusar_disparo = ("fila/falhas-1",)
    _avancar(api, rodada_atual=70, lote_vermelho=fila.ler_lote("#1@a,#2@b"), falhas_do_lote=["tests/test_x.py"])
    assert ("atualizar", 1, "a") in api.acoes                # o 1 vai um a um
    assert ("disparar", "fila/falhas-2", {"escopo": "falhas", "falhas": "#2@b", "testes": "tests/test_x.py"}) \
        in api.acoes


def _depois_do_lote(falhas_1, falhas_2, mais=()):
    vermelho = dict(_rodada(50, "failure", criada="2026-11-30T01:00:00Z", titulo="fila lote #1@a,#2@b"),
                    updated_at="2026-11-30T01:40:00Z")
    prs = [_pr(1, "a"), _pr(2, "b")] + [_pr(n, s) for n, s in mais]
    atras = {"a": 1, "b": 1} | {s: 1 for _, s in mais}
    return ApiComFalhas(prs, atras=atras, em_curso=[vermelho], recentes=falhas_1 + falhas_2)


def _falhas(id_, n, sha, conclusao, status="completed", criada="2026-11-30T01:35:00Z"):
    return _rodada(id_, conclusao, status=status, criada=criada, titulo=f"fila falhas #{n}@{sha}")


def test_inocente_volta_ao_lote_e_culpado_segue_um_a_um(lote):
    api = _depois_do_lote([_falhas(81, 1, "a", "success")], [_falhas(82, 2, "b", "failure")], mais=[(3, "c")])
    _avancar(api)
    assert _tipos(api, "disparar")[0][2] == {"escopo": "pr", "lote": "#1@a,#3@c"}
    assert ("atualizar", 2, "b") in api.acoes and ("atualizar", 1, "a") not in api.acoes


def test_falhas_em_andamento_seguram_so_o_membro(lote):
    api = _depois_do_lote([_falhas(81, 1, "a", None, status="in_progress")], [_falhas(82, 2, "b", "success")],
                          mais=[(3, "c")])
    _avancar(api)
    assert _tipos(api, "disparar")[0][2] == {"escopo": "pr", "lote": "#2@b,#3@c"}
    assert not _tipos(api, "atualizar")


def test_falhas_de_um_lote_antigo_nao_inocentam(lote):
    """Inocentado por um lote anterior e de novo num lote vermelho: falha que só aparece com dois PRs juntos."""
    antiga = _falhas(81, 1, "a", "success", criada="2026-11-30T00:10:00Z")
    api = _depois_do_lote([antiga], [_falhas(82, 2, "b", "success")])
    _avancar(api)
    assert ("atualizar", 1, "a") in api.acoes


def test_inocentado_que_cai_em_outro_lote_vermelho_vai_um_a_um(lote):
    atual = _rodada(90, None, status="in_progress", titulo="fila lote #1@a,#2@b")
    api = ApiComFalhas([_pr(1, "a"), _pr(2, "b")], atras={"a": 1, "b": 1}, em_curso=[atual],
                       recentes=[_falhas(81, 1, "a", "success")])
    _avancar(api, rodada_atual=90, lote_vermelho=fila.ler_lote("#1@a,#2@b"), falhas_do_lote=["tests/test_x.py"])
    assert ("atualizar", 1, "a") in api.acoes
    assert any(a[1] == "fila/falhas-2" for a in _tipos(api, "disparar"))


def test_rodada_das_falhas_nunca_conta_como_ci_do_pr(lote):
    verde = _falhas(81, 1, "a", "success")
    api = ApiFalsa([_pr(1, "a")], atras={"a": 0}, rodadas={"a": [verde]})
    _avancar(api)
    assert not _tipos(api, "mesclar")


def test_falhas_roda_so_arquivos_que_existem(tmp_path):
    falhas = _carregar("falhas")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_a.py").write_text("", encoding="utf-8")
    assert falhas.arquivos_pedidos("tests/test_a.py, tests/novo_de_outro_pr.py,tests/test_a.py,../x.py", tmp_path) \
        == ["tests/test_a.py"]


def _arvore_de_testes(raiz, tamanhos):
    for nome, tamanho in tamanhos.items():
        arq = raiz / nome
        arq.parent.mkdir(parents=True, exist_ok=True)
        arq.write_text("#" * tamanho, encoding="utf-8")


def test_parte_por_arquivo_cobre_tudo_uma_vez(tmp_path):
    """Pré-teste (26/12/2026): com CI_PARTE, cada parte recebe só os seus arquivos, em vez de todo processo do pytest
    coletar os 2.000 arquivos e descartar 5/6 (8 a 14 min de coleta por rodada no #2383). Oráculo: as partes juntas
    dão a lista inteira, sem repetir arquivo, e a conta é a mesma em toda máquina."""
    falhas = _carregar("falhas")
    tamanhos = {f"tests/test_{i:02d}.py": (i * 37) % 500 + 10 for i in range(40)}
    tamanhos["tests/sub/test_dentro.py"] = 900
    _arvore_de_testes(tmp_path, tamanhos)
    (tmp_path / "tests" / "conftest.py").write_text("", encoding="utf-8")
    (tmp_path / "tests" / "apoio.py").write_text("", encoding="utf-8")
    todos = sorted(tamanhos)
    for pedido in (todos, ["tests"]):
        partes = [falhas.arquivos_da_parte(pedido, i, 6, tmp_path) for i in range(1, 7)]
        juntos = [a for p in partes for a in p]
        assert sorted(juntos) == todos                      # nem falta nem sobra (conftest e apoio não são testes)
        assert len(juntos) == len(set(juntos))
        assert partes == [falhas.arquivos_da_parte(pedido, i, 6, tmp_path) for i in range(1, 7)]
        # equilíbrio pelo tamanho: nenhuma parte passa do ideal mais o maior arquivo
        carga = [sum(tamanhos[a] for a in p) for p in partes]
        assert max(carga) <= sum(tamanhos.values()) / 6 + max(tamanhos.values())
    assert falhas.arquivos_da_parte(todos, 1, 1, tmp_path) == todos


def test_parte_por_arquivo_tira_ci_parte_dos_processos(tmp_path, monkeypatch):
    """Os processos do pytest recebem só os arquivos da parte e sem CI_PARTE: o conftest não divide de novo por teste."""
    falhas = _carregar("falhas")
    _arvore_de_testes(tmp_path, {f"tests/test_{i}.py": 50 + i for i in range(9)})
    (tmp_path / "lista.txt").write_text("tests\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CI_PARTE", "2/3")
    chamadas = []

    class Feito:
        returncode, stdout, stderr = 5, "", ""

    def rodar(args, **kw):
        chamadas.append((args, (kw.get("env") or {}).get("CI_PARTE", "ausente")))
        return Feito()
    monkeypatch.setattr(falhas.subprocess, "run", rodar)
    assert falhas.main(["--lista", "lista.txt", "-q"]) == 0
    esperados = falhas.arquivos_da_parte(["tests"], 2, 3, tmp_path)
    assert esperados and chamadas
    for args, parte in chamadas:
        assert parte == "ausente"
        assert [a for a in args if a.startswith("tests")] == esperados


def test_workflow_falhas_nunca_mescla():
    texto = (RAIZ / ".github" / "workflows" / "testes.yml").read_text(encoding="utf-8")
    assert "options: [completa, pr, lentos, falhas]" in texto
    assert "format('fila falhas {0}', inputs.falhas)" in texto
    # PR_VERDE e LOTE_VERDE vêm só de inputs.pr e inputs.lote, que a rodada das falhas não usa
    assert "inputs.falhas" not in "".join(l for l in texto.splitlines() if "PR_VERDE" in l or "LOTE_VERDE" in l)


# --- pré-teste e lote empilhado (30/11/2026, Eng. Rodrigo: «pipeline contínuo de PRs sendo mesclados à main») -------
def _evento(id_, conclusao, status="completed", criada="2026-11-30T04:00:00Z"):
    return dict(_rodada(id_, conclusao, status=status, criada=criada), event="pull_request")


def test_pre_teste_vermelho_ou_rodando_fica_fora_do_lote(lote):
    agora = fila.dt.datetime.now(fila.dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    api = ApiFalsa([_pr(1, "a"), _pr(2, "b"), _pr(3, "c"), _pr(4, "d")], atras={s: 1 for s in "abcd"},
                   rodadas={"b": [_evento(20, "failure")], "c": [_evento(21, None, status="in_progress", criada=agora)],
                            "d": [_evento(22, "success")]})
    _avancar(api)
    assert _tipos(api, "disparar")[0][2]["lote"] == "#1@a,#4@d"
    assert not _tipos(api, "atualizar")                      # nem um a um: o vermelho espera a correção da frente


def test_pre_teste_vermelho_deste_job_conta_mesmo_com_a_rodada_em_andamento(lote):
    api = ApiFalsa([_pr(1, "a"), _pr(2, "b"), _pr(3, "c")], atras={s: 1 for s in "abc"})
    _avancar(api, rodada_atual=99, pre_vermelho=(2, "b"))
    assert _tipos(api, "disparar")[0][2]["lote"] == "#1@a,#3@c"


def test_pre_teste_preso_ha_mais_de_uma_hora_nao_segura_o_pr(lote):
    api = ApiFalsa([_pr(1, "a"), _pr(2, "b")], atras={"a": 1, "b": 1},
                   rodadas={"b": [_evento(21, None, status="queued", criada="2026-11-29T01:00:00Z")]})
    _avancar(api)
    assert _tipos(api, "disparar")[0][2]["lote"] == "#1@a,#2@b"


def _lote_rodando(titulo="fila lote #1@a,#2@b", id_=60):
    return dict(_rodada(id_, None, status="in_progress", titulo=titulo), head_sha="arvore-do-lote")


def test_com_ci_hospedado_o_proximo_lote_vai_por_cima_do_que_roda(lote, monkeypatch):
    monkeypatch.setenv("CI_HOSPEDADO", "1")
    api = ApiFalsa([_pr(1, "a"), _pr(2, "b"), _pr(3, "c"), _pr(4, "d")], atras={s: 1 for s in "abcd"},
                   em_curso=[_lote_rodando()])
    _avancar(api)
    assert ("mover_ramo", "fila/lote2", "arvore-do-lote") in api.acoes
    assert [a[2] for a in _tipos(api, "juntar")] == ["c", "d"]       # os do lote de baixo não entram de novo
    assert _tipos(api, "disparar") == [("disparar", "fila/lote2", {"escopo": "pr", "lote": "#3@c,#4@d",
                                                                   "base": "#1@a,#2@b"})]


def test_sem_ci_hospedado_ou_com_dois_lotes_rodando_nao_empilha(lote, monkeypatch):
    api = ApiFalsa([_pr(1, "a"), _pr(2, "b"), _pr(3, "c"), _pr(4, "d")], atras={s: 1 for s in "abcd"},
                   em_curso=[_lote_rodando()])
    _avancar(api)
    assert not _tipos(api, "disparar") and not _tipos(api, "juntar")
    monkeypatch.setenv("CI_HOSPEDADO", "1")
    api = ApiFalsa([_pr(n, s) for n, s in zip(range(1, 7), "abcdef")], atras={s: 1 for s in "abcdef"},
                   em_curso=[_lote_rodando(), _lote_rodando("fila lote #3@c,#4@d sobre #1@a,#2@b", 61)])
    _avancar(api)
    assert not _tipos(api, "disparar") and not _tipos(api, "juntar")


def test_lote_empilhado_verde_espera_o_de_baixo(lote):
    api = ApiFalsa([_pr(1, "a"), _pr(2, "b"), _pr(3, "c"), _pr(4, "d")], atras={s: 1 for s in "abcd"},
                   em_curso=[_lote_rodando()])
    _avancar(api, rodada_atual=61, lote_verde=[(3, "c"), (4, "d")], lote_base=[(1, "a"), (2, "b")])
    assert not _tipos(api, "mesclar")


def test_lote_de_baixo_verde_mescla_tambem_o_empilhado_que_ja_passou(lote):
    cima = _rodada(61, "success", titulo="fila lote #3@c,#4@d sobre #1@a,#2@b", criada="2026-11-30T04:20:00Z")
    baixo = _rodada(60, None, status="in_progress", titulo="fila lote #1@a,#2@b")
    baixo_concluido = dict(baixo, status="completed", conclusion="success")

    class Api(ApiFalsa):
        def rodadas(self, head_sha=None, status=None):
            if status == "completed":
                return [cima, baixo_concluido]           # a própria rodada do lote de baixo, vista já concluída
            return super().rodadas(head_sha, status)

    api = Api([_pr(1, "a"), _pr(2, "b"), _pr(3, "c"), _pr(4, "d")], atras={s: 1 for s in "abcd"})
    _avancar(api, rodada_atual=60, lote_verde=[(1, "a"), (2, "b")])
    assert [a[1] for a in _tipos(api, "mesclar")] == [1, 2, 3, 4]


def test_lote_de_baixo_vermelho_o_empilhado_verde_nao_mescla_e_volta_a_um_lote(lote):
    cima = _rodada(61, "success", titulo="fila lote #3@c,#4@d sobre #1@a,#2@b", criada="2026-11-30T04:20:00Z")
    baixo = _rodada(60, "failure", titulo="fila lote #1@a,#2@b", criada="2026-11-30T04:00:00Z")
    api = ApiFalsa([_pr(1, "a"), _pr(2, "b"), _pr(3, "c"), _pr(4, "d")], atras={s: 1 for s in "abcd"},
                   em_curso=[cima, baixo])
    _avancar(api)
    assert not _tipos(api, "mesclar")
    assert _tipos(api, "disparar")[0][2]["lote"] == "#3@c,#4@d"     # o 1 e o 2 seguem pelas falhas/um a um


def test_lote_vermelho_escondido_por_um_empilhado_verde_continua_vermelho(lote):
    cima = _rodada(61, "success", titulo="fila lote #3@c,#4@d sobre #1@a,#2@b", criada="2026-11-30T04:20:00Z")
    baixo = _rodada(60, "failure", titulo="fila lote #1@a,#2@b", criada="2026-11-30T04:00:00Z")
    assert set(fila.membros_vermelhos(ApiFalsa([], em_curso=[cima, baixo]), None)) == {(1, "a"), (2, "b")}


def test_testes_afetados_pelo_grafo_de_importacoes(tmp_path):
    """tools/ci/afetados.py: teste que importa (direta ou indiretamente) o módulo mudado entra; configuração = tudo."""
    afetados = _carregar("afetados")
    (tmp_path / "estructo" / "sub").mkdir(parents=True)
    (tmp_path / "tests").mkdir()
    (tmp_path / "estructo" / "__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "estructo" / "sub" / "__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "estructo" / "sub" / "base.py").write_text("X = 1\n", encoding="utf-8")
    (tmp_path / "estructo" / "sub" / "meio.py").write_text("from .base import X\n", encoding="utf-8")
    (tmp_path / "estructo" / "sub" / "tabela.json").write_text("{}", encoding="utf-8")
    (tmp_path / "estructo" / "solto.py").write_text("Y = 2\n", encoding="utf-8")
    (tmp_path / "tests" / "test_meio.py").write_text("from estructo.sub.meio import X\n", encoding="utf-8")
    (tmp_path / "tests" / "test_solto.py").write_text("def f():\n    import estructo.solto\n", encoding="utf-8")
    assert afetados.escolher(["estructo/sub/base.py"], tmp_path) == ["tests/test_meio.py"]
    assert afetados.escolher(["estructo/solto.py"], tmp_path) == ["tests/test_solto.py"]
    assert afetados.escolher(["estructo/sub/tabela.json"], tmp_path) == ["tests/test_meio.py"]
    assert afetados.escolher(["tests/conftest.py"], tmp_path) is None
    assert afetados.escolher(["requirements-dev.txt"], tmp_path) is None
    assert afetados.escolher(["docs/ROADMAP.md"], tmp_path) == []


def test_pr_so_de_documentacao_tambem_chama_a_fila():
    """30/11/2026: com paths-ignore no pull_request, o #851 (só docs/) não gerava rodada e ninguém o punha na fila."""
    texto = (RAIZ / ".github" / "workflows" / "testes.yml").read_text(encoding="utf-8")
    bloco = texto.split("  pull_request:\n", 1)[1].split("  workflow_dispatch:", 1)[0]
    assert "paths-ignore" not in bloco


def test_tirar_fila_conflito_devolve_o_pr_a_fila():
    """30/11/2026: o #885 ficou parado com o conflito resolvido e o rótulo tirado, porque tirar rótulo não gerava rodada.
    Agora o unlabeled do `fila-conflito` roda o pré-teste e chama a fila; tirar outro rótulo não roda nada nem cancela
    o pré-teste em curso (grupo de concorrência próprio)."""
    texto = (RAIZ / ".github" / "workflows" / "testes.yml").read_text(encoding="utf-8")
    bloco = texto.split("  pull_request:\n", 1)[1].split("  workflow_dispatch:", 1)[0]
    assert "unlabeled" in bloco
    so_conflito = "(github.event.action != 'unlabeled' || github.event.label.name == 'fila-conflito')"
    for job in ("pre-teste", "fila-pr"):
        corpo = texto.split(f"\n  {job}:\n", 1)[1].split("\n  steps:", 1)[0].split("runs-on", 1)[0]
        assert so_conflito in corpo, job
    grupo = texto.split("concurrency:", 1)[1].split("cancel-in-progress", 1)[0]
    assert "github.event.label.name != 'fila-conflito' && github.run_id" in grupo


# --- sempre em lote (10/12/2026, Eng. Rodrigo: «sempre que possível, mesclar em lote») ------------------------------
def test_empilhados_entram_na_fila_logo_depois_do_pr_de_baixo():
    prs = [_pr(5, "e"), _pr(3, "c", base="ramo-1"), _pr(1, "a"), _pr(4, "d", base="ramo-3"),
           _pr(6, "f", base="ramo-9"), _pr(9, "i", rotulos=())]
    assert [p["number"] for p in fila.na_fila(prs)] == [1, 3, 4, 5]   # o 6 está sobre um PR sem `pronto`: fica fora


def test_cadeia_empilhada_vai_inteira_no_mesmo_lote(lote):
    api = ApiFalsa([_pr(1, "a"), _pr(2, "b", base="ramo-1"), _pr(3, "c", base="ramo-2"), _pr(4, "d")],
                   atras={s: 1 for s in "abcd"})
    _avancar(api)
    assert _tipos(api, "disparar") == [("disparar", "fila/lote", {"escopo": "pr", "lote": "#1@a,#2@b,#3@c,#4@d"})]
    assert ("travar", fila.RAMO_TRAVA) in api.acoes and api.acoes[-1] == ("destravar", fila.RAMO_TRAVA)


def test_empilhado_cujo_pr_de_baixo_deu_conflito_nao_entra_nem_vai_um_a_um(lote):
    api = ApiFalsa([_pr(1, "a"), _pr(2, "b", base="ramo-1"), _pr(3, "c"), _pr(4, "d")], atras={s: 1 for s in "abcd"},
                   conflito={1})
    api.conflito_no_lote = (1,)
    _avancar(api)
    assert _tipos(api, "disparar")[0][2]["lote"] == "#3@c,#4@d"
    assert not [a for a in api.acoes if a[0] in ("atualizar", "disparar") and a[1] in (2, "ramo-2")]


def test_lote_verde_com_cadeia_muda_a_base_do_empilhado_depois_de_mesclar_o_de_baixo(lote):
    """De baixo que não está contido no de cima (recebeu commit depois): um a um, como antes."""
    api = ApiFalsa([_pr(1, "a"), _pr(2, "b", base="ramo-1")], atras={"a": 1, "b": 1})
    _avancar(api, lote_verde=[(1, "a"), (2, "b")])
    assert [a[:2] for a in api.acoes if a[0] in ("mesclar", "mudar_base")] == [("mesclar", 1), ("mudar_base", 2),
                                                                             ("mesclar", 2)]


def test_lote_verde_com_pilha_inteira_mescla_pelo_topo(lote):
    """11/12/2026: no lote das 21h53 o squash do #1412 e do #1432 deixou #1417, #1444, #1445 e #1453 em conflito com a
    main (405), com a árvore do lote verde. Pilha inteira no lote: entra o topo, que contém os de baixo, e eles fecham."""
    api = ApiFalsa([_pr(1, "a"), _pr(2, "b", base="ramo-1"), _pr(3, "c", base="ramo-2"), _pr(4, "d")],
                   atras={s: 1 for s in "abcd"})
    api.contidos = {("b", "a"), ("c", "b"), ("c", "a")}
    _avancar(api, lote_verde=[(1, "a"), (2, "b"), (3, "c"), (4, "d")])
    assert [a[:2] for a in api.acoes if a[0] in ("mesclar", "mudar_base", "fechar")] == [
        ("mudar_base", 3), ("mesclar", 3), ("fechar", 2), ("fechar", 1), ("mesclar", 4)]


def test_lote_verde_topo_em_conflito_com_a_main_deixa_entrar_o_de_baixo(lote):
    """Oráculo: o lote das 11h07 de 26/12/2026 (#2440 com o #2421 empilhado, que o contém). A main andou durante o lote,
    o topo #2421 deu 405 (conflito) e o #2440, limpo com a main, não entrava. Agora o de baixo entra sozinho com o
    commit do lote, e o topo fica aberto para juntar a main."""
    class Api(ApiFalsa):
        def mesclar(self, n, sha, titulo):
            if n == 2:
                raise fila.ErroApi(405, "Pull Request has merge conflicts")
            super().mesclar(n, sha, titulo)
    api = Api([_pr(1, "a"), _pr(2, "b", base="ramo-1")], atras={"a": 1, "b": 1})
    api.contidos = {("b", "a")}
    _avancar(api, lote_verde=[(1, "a"), (2, "b")])
    assert [a[:2] for a in api.acoes if a[0] in ("mesclar", "mudar_base", "fechar")] == [
        ("mudar_base", 2), ("mesclar", 1)]
    assert 2 in api.prs and 1 not in api.prs


def test_lote_verde_topo_que_mescla_nao_tenta_o_de_baixo_de_novo(lote):
    """Sem falha no topo nada muda: entra o topo, o de baixo fecha (o mesmo do teste da pilha pelo topo)."""
    api = ApiFalsa([_pr(1, "a"), _pr(2, "b", base="ramo-1")], atras={"a": 1, "b": 1})
    api.contidos = {("b", "a")}
    _avancar(api, lote_verde=[(1, "a"), (2, "b")])
    assert [a[:2] for a in api.acoes if a[0] in ("mesclar", "fechar")] == [("mesclar", 2), ("fechar", 1)]


def test_empilhado_fora_do_lote_sobre_pr_fechado_pelo_topo_vai_para_a_main(lote):
    """13/12/2026: o #1510 (sobre o ramo do #1503) ficou órfão quando o #1503 foi fechado ao entrar pelo #1507."""
    api = ApiFalsa([_pr(1, "a"), _pr(2, "b", base="ramo-1"), _pr(5, "e", base="ramo-1")],
                   atras={s: 1 for s in "abe"}, rodadas={"e": [_rodada(9, None, status="in_progress")]})
    api.contidos = {("b", "a")}
    _avancar(api, lote_verde=[(1, "a"), (2, "b")])
    assert ("fechar", 1) in api.acoes and ("mudar_base", 5, "main") in api.acoes


def test_empilhado_nao_mescla_com_o_pr_de_baixo_aberto(lote):
    api = ApiFalsa([_pr(1, "x9"), _pr(2, "b", base="ramo-1")], atras={"x9": 0, "b": 1})
    _avancar(api, lote_verde=[(1, "a"), (2, "b")])                   # o 1 mudou de commit: não mescla por este lote
    assert not _tipos(api, "mesclar") and not _tipos(api, "mudar_base")


def test_empilhado_vai_por_cima_do_lote_em_que_esta_o_pr_de_baixo(lote, monkeypatch):
    monkeypatch.setenv("CI_HOSPEDADO", "1")
    api = ApiFalsa([_pr(1, "a"), _pr(2, "b"), _pr(3, "c", base="ramo-1"), _pr(4, "d")], atras={s: 1 for s in "abcd"},
                   em_curso=[_lote_rodando()])
    _avancar(api)
    assert _tipos(api, "disparar") == [("disparar", "fila/lote2", {"escopo": "pr", "lote": "#3@c,#4@d",
                                                                   "base": "#1@a,#2@b"})]


def test_pronto_sozinho_espera_o_pre_teste_dos_outros_para_ir_em_lote(lote):
    agora = fila.dt.datetime.now(fila.dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    api = ApiFalsa([_pr(1, "a"), _pr(2, "b")], atras={"a": 1, "b": 1},
                   rodadas={"b": [_evento(21, None, status="in_progress", criada=agora)]})
    _avancar(api)
    assert not _tipos(api, "disparar") and not _tipos(api, "atualizar")


def test_trava_solta_logo_esta_fila_monta_o_lote(lote):
    class Api(ApiFalsa):
        recusas = 2

        def travar(self, ramo, validade_s):
            if self.recusas:
                self.recusas -= 1
                return False
            return super().travar(ramo, validade_s)
    api = Api([_pr(1, "a"), _pr(2, "b")], atras={"a": 1, "b": 1})
    _avancar(api)
    assert _tipos(api, "disparar")[0][2]["lote"] == "#1@a,#2@b"


def test_outra_fila_montando_o_lote_esta_para(lote):
    api = ApiFalsa([_pr(1, "a"), _pr(2, "b")], atras={"a": 1, "b": 1})
    api.trava_ocupada = True
    _avancar(api)
    assert not _tipos(api, "disparar") and not _tipos(api, "juntar") and not _tipos(api, "atualizar")


def test_empilhado_cujo_pr_de_baixo_ja_mesclou_vai_para_a_main_e_entra_no_lote(lote):
    api = ApiFalsa([_pr(2, "b", base="ramo-1"), _pr(3, "c"), _pr(4, "d", base="ramo-velho")],
                   atras={s: 1 for s in "bcd"})
    api.mesclados = ("ramo-1",)                                     # o ramo-velho não foi mesclado: fica como está
    _avancar(api)
    assert _tipos(api, "mudar_base") == [("mudar_base", 2, "main")]
    assert _tipos(api, "disparar")[0][2]["lote"] == "#2@b,#3@c"


def test_pre_teste_sempre_confere_nomes_de_obras_e_registros(tmp_path):
    """12/12/2026: nome de obra em docs/duvidas e cabeçalho do diário só caíam no lote (o pré-teste não os escolhia)."""
    afetados = _carregar("afetados")
    (tmp_path / "tests").mkdir()
    for nome in afetados.SEMPRE:
        (tmp_path / nome).write_text("", encoding="utf-8")
    assert afetados.com_os_de_sempre([], tmp_path) == list(afetados.SEMPRE)
    assert afetados.com_os_de_sempre(["tests/test_x.py", "tests/test_registros_docs.py"], tmp_path) == [
        "tests/test_x.py", "tests/test_registros_docs.py", "tests/test_sem_nomes_de_obras.py",
        "tests/test_sem_importacoes_sobrando.py"]


def test_testes_afetados_ate_duas_importacoes_do_que_mudou(tmp_path):
    """11/12/2026: no pré-teste, só testes a até 2 importações do que mudou (base -> meio -> topo; test_meio importa o
    meio, a 2 da base; test_topo importa o topo, a 3). Sem limite, entram todos, como antes."""
    afetados = _carregar("afetados")
    (tmp_path / "estructo").mkdir()
    (tmp_path / "tests").mkdir()
    (tmp_path / "estructo" / "__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "estructo" / "base.py").write_text("X = 1\n", encoding="utf-8")
    (tmp_path / "estructo" / "meio.py").write_text("from estructo.base import X\n", encoding="utf-8")
    (tmp_path / "estructo" / "topo.py").write_text("from estructo.meio import X\n", encoding="utf-8")
    (tmp_path / "tests" / "test_base.py").write_text("from estructo.base import X\n", encoding="utf-8")
    (tmp_path / "tests" / "test_meio.py").write_text("from estructo.meio import X\n", encoding="utf-8")
    (tmp_path / "tests" / "test_topo.py").write_text("from estructo.topo import X\n", encoding="utf-8")
    todos = ["tests/test_base.py", "tests/test_meio.py", "tests/test_topo.py"]
    assert afetados.escolher(["estructo/base.py"], tmp_path) == todos
    assert afetados.escolher(["estructo/base.py"], tmp_path, profundidade=2) == todos[:2]
    assert afetados.escolher(["estructo/base.py"], tmp_path, profundidade=1) == todos[:1]
    assert afetados.escolher(["tests/test_topo.py"], tmp_path, profundidade=2) == ["tests/test_topo.py"]


def test_pilha_com_o_meio_em_conflito_entra_pelo_topo_e_os_de_baixo_sao_fechados(lote):
    """11/12/2026, pilha VI.10b3: #1326–#1331 conflitavam com a main e o #1340, no topo, já tinha trazido a main e
    resolvido. O topo entra no lote sozinho, levando os de baixo; verde, é mesclado e os de baixo são fechados."""
    prs = [_pr(1, "a"), _pr(2, "b", base="ramo-1"), _pr(3, "c", base="ramo-2"), _pr(4, "d", base="ramo-3"), _pr(5, "e")]
    api = ApiFalsa(prs, atras={s: 1 for s in "abcde"})
    api.conflito_no_lote = (2,)
    api.contidos = {("d", "b"), ("d", "c")}
    _avancar(api)
    assert _tipos(api, "disparar")[0][2]["lote"] == "#1@a,#5@e,#4@d"
    api = ApiFalsa([_pr(1, "a"), _pr(2, "b", base="ramo-1"), _pr(3, "c", base="ramo-2"), _pr(4, "d", base="ramo-3")],
                   atras={s: 1 for s in "abcd"})
    api.contidos = {("d", "b"), ("d", "c")}
    _avancar(api, lote_verde=[(1, "a"), (4, "d")])
    assert [a[:2] for a in api.acoes if a[0] in ("mesclar", "mudar_base", "fechar")] == [
        ("mesclar", 1), ("mudar_base", 4), ("mesclar", 4), ("fechar", 3), ("fechar", 2)]


def test_topo_que_nao_contem_os_de_baixo_nao_entra_nem_fecha_ninguem(lote):
    prs = [_pr(1, "a"), _pr(2, "b", base="ramo-1"), _pr(3, "c", base="ramo-2"), _pr(5, "e")]
    api = ApiFalsa(prs, atras={s: 1 for s in "abce"})
    api.conflito_no_lote = (2,)
    api.contidos = {("c", "x")}
    _avancar(api)
    assert _tipos(api, "disparar")[0][2]["lote"] == "#1@a,#5@e"
    api = ApiFalsa([_pr(2, "b", base="ramo-1"), _pr(3, "c", base="ramo-2"), _pr(1, "a")], atras={s: 1 for s in "abc"})
    _avancar(api, lote_verde=[(3, "c")])
    assert not _tipos(api, "mesclar") and not _tipos(api, "fechar")


def test_pre_teste_so_em_pr_com_base_na_main():
    """11/12/2026: empilhado não roda pré-teste (vai no lote com o de baixo); a pilha VI.5 da OBRA-9 ocupou 12 dos 20 jobs
    hospedados com 6 pré-testes juntos e as partes do lote esperaram 16 min. A fila-pr continua rodando no empilhado."""
    texto = (RAIZ / ".github" / "workflows" / "testes.yml").read_text(encoding="utf-8")
    pre = texto.split("\n  pre-teste:\n", 1)[1].split("runs-on", 1)[0]
    fila_pr = texto.split("\n  fila-pr:\n", 1)[1].split("runs-on", 1)[0]
    assert "github.event.pull_request.base.ref == 'main'" in pre
    assert "base.ref" not in fila_pr


# --- lote empilhado vermelho por culpa do lote de baixo (11/12/2026) ------------------------------------------------
def test_empilhado_vermelho_com_o_de_baixo_vermelho_nao_marca_os_membros():
    """11/12/2026: o lote das 20h58 caiu pelo #1443 e derrubou o empilhado das 21h08; #1331 e #1438 ficaram marcados
    vermelhos sem rodada de falhas e, empilhados, nunca vão um a um. A queda do de cima não diz nada dos membros dele."""
    baixo = _rodada(10, "failure", criada="2026-12-11T20:58:00Z", titulo="fila lote #1@a,#2@b")
    cima = _rodada(11, "failure", criada="2026-12-11T21:08:00Z", titulo="fila lote #3@c sobre #1@a,#2@b")
    api = ApiFalsa([], em_curso=[baixo, cima])
    assert fila.lote_de_baixo_nao_verde(api, fila.ler_lote("#1@a,#2@b"))
    assert set(fila.membros_vermelhos(api, None)) == {(1, "a"), (2, "b")}


def test_empilhado_vermelho_com_o_de_baixo_verde_marca_os_membros():
    baixo = _rodada(10, "success", criada="2026-12-11T20:58:00Z", titulo="fila lote #1@a,#2@b")
    cima = _rodada(11, "failure", criada="2026-12-11T21:08:00Z", titulo="fila lote #3@c sobre #1@a,#2@b")
    api = ApiFalsa([], em_curso=[baixo, cima])
    assert not fila.lote_de_baixo_nao_verde(api, fila.ler_lote("#1@a,#2@b"))
    assert (3, "c") in fila.membros_vermelhos(api, None)


def test_lote_empilhado_que_acabou_de_cair_com_o_de_baixo_vermelho_nao_roda_falhas(lote):
    baixo = _rodada(10, "failure", criada="2026-12-11T20:58:00Z", titulo="fila lote #1@a")
    atual = _rodada(70, None, status="in_progress", titulo="fila lote #2@b sobre #1@a")
    api = ApiComFalhas([_pr(1, "a"), _pr(2, "b", base="ramo-1")], atras={"a": 1, "b": 1}, em_curso=[baixo, atual])
    _avancar(api, rodada_atual=70, lote_vermelho=fila.ler_lote("#2@b"), lote_base=fila.ler_lote("#1@a"),
             falhas_do_lote=["tests/test_x.py"])
    assert not any(a[1] == "fila/falhas-2" for a in _tipos(api, "disparar"))
    assert ("atualizar", 2, "b") not in api.acoes


# --- 20/12/2026: leitura da API com falha passageira do GitHub ---------------------------------------------------------
class _Resposta:
    def __init__(self, texto: str):
        self._texto = texto

    def read(self):
        return self._texto.encode()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def _api_com_respostas(monkeypatch, respostas):
    import io
    import urllib.error
    chamadas = []

    def abrir(req, timeout=60):
        chamadas.append(req.get_method())
        r = respostas.pop(0)
        if isinstance(r, int):
            raise urllib.error.HTTPError(req.full_url, r, "erro", {}, io.BytesIO(b"{}"))
        return _Resposta(r)
    api = fila.Api("t", "dono/repo")
    monkeypatch.setattr(fila.Api, "_abrir", staticmethod(abrir))
    monkeypatch.setattr(fila.Api, "PAUSA_LEITURA", 0.0)
    return api, chamadas


def test_leitura_tenta_de_novo_no_503(monkeypatch):
    """Oráculo: o caso de 20/12/2026 (lote #1851/#1852 verde perdido por um 503 em GET /pulls). Dois 503 e depois a
    resposta: a leitura devolve a resposta na 3ª tentativa."""
    api, chamadas = _api_com_respostas(monkeypatch, [503, 502, '[{"number": 1}]'])
    assert api.prs_abertos() == [{"number": 1}]
    assert chamadas == ["GET", "GET", "GET"]


def test_leitura_desiste_depois_das_tentativas_e_nao_repete_4xx(monkeypatch):
    api, chamadas = _api_com_respostas(monkeypatch, [503] * fila.Api.TENTATIVAS_LEITURA)
    with pytest.raises(fila.ErroApi) as e:
        api.prs_abertos()
    assert e.value.status == 503 and len(chamadas) == fila.Api.TENTATIVAS_LEITURA
    api, chamadas = _api_com_respostas(monkeypatch, [404])
    with pytest.raises(fila.ErroApi):
        api.prs_abertos()
    assert chamadas == ["GET"]


def test_prs_abertos_le_todas_as_paginas(monkeypatch):
    """Oráculo: o caso de 26/12/2026 (109 PRs abertos; o #2401 estava na 2ª página e o lote verde não o mesclou).
    Página 1 com 100 PRs e página 2 com 9: a fila vê os 109, e para de pedir na página incompleta."""
    import json as _json
    p1 = _json.dumps([{"number": n} for n in range(2600, 2500, -1)])
    p2 = _json.dumps([{"number": n} for n in range(2409, 2400, -1)])
    api, chamadas = _api_com_respostas(monkeypatch, [p1, p2])
    numeros = [p["number"] for p in api.prs_abertos()]
    assert len(numeros) == 109 and 2401 in numeros and numeros[0] == 2600
    assert chamadas == ["GET", "GET"]


def test_prs_abertos_pagina_cheia_pede_a_seguinte(monkeypatch):
    """Exatamente 100 abertos: a página 2 vem vazia e a leitura para nela (2 pedidos, 100 PRs)."""
    import json as _json
    api, chamadas = _api_com_respostas(monkeypatch, [_json.dumps([{"number": n} for n in range(100)]), "[]"])
    assert len(api.prs_abertos()) == 100 and chamadas == ["GET", "GET"]


def test_escrita_nunca_tenta_de_novo(monkeypatch):
    """Um merge ou rótulo nunca é repetido: escrita com 503 sobe na 1ª tentativa."""
    api, chamadas = _api_com_respostas(monkeypatch, [503, "{}"])
    with pytest.raises(fila.ErroApi):
        api._req("PUT", "/pulls/1/merge", {})
    assert chamadas == ["PUT"]


# --- pré-teste cede a vez ao lote (24/12/2026) ------------------------------------------------------------------------
def _passo_afetados(tmp_path, parte: str, linhas: int, jobs_lote_na_fila: int, outros: int) -> dict:
    """Roda o passo «testes afetados» do pré-teste com gh, python3 e git falsos; devolve o que ele grava no GITHUB_ENV."""
    import os
    import re
    import stat
    import subprocess
    texto = (RAIZ / ".github" / "workflows" / "testes.yml").read_text(encoding="utf-8")
    pre = texto.split("\n  pre-teste:\n", 1)[1].split("\n  fila-pr:\n", 1)[0]
    bloco = pre.split("      - name: testes afetados\n", 1)[1].split("        run: |\n", 1)[1].split("\n      - ", 1)[0]
    script = "\n".join(l[10:] for l in bloco.splitlines())
    script = re.sub(r"\$\{\{ github\.repository \}\}", "dono/repo", script).replace("${{ github.run_id }}", "1")
    binario = tmp_path / "bin"
    binario.mkdir()
    falsos = {
        "gh": f"""#!/bin/sh
case "$*" in
  *"status=in_progress"*"event=pull_request"*) echo {outros} ;;
  *"status=in_progress"*) [ {jobs_lote_na_fila} -gt 0 ] && echo 99 ;;
  *"/runs/99/jobs"*) echo {jobs_lote_na_fila} ;;
  *"status=queued"*) echo 0 ;;
esac
""",
        "python3": f"""#!/bin/sh
case "$*" in
  *afetados.py*) i=0; : > afetados.txt; while [ $i -lt {linhas} ]; do echo tests/test_$i.py >> afetados.txt; i=$((i+1)); done ;;
  *) echo tests/test_sempre.py ;;
esac
""",
        "git": "#!/bin/sh\nexit 0\n",
    }
    for nome, corpo in falsos.items():
        (binario / nome).write_text(corpo)
        (binario / nome).chmod(stat.S_IRWXU)
    env_arq = tmp_path / "env"
    env_arq.write_text("")
    amb = dict(os.environ, PATH=f"{binario}:{os.environ['PATH']}", GITHUB_ENV=str(env_arq), CI_PARTE=parte)
    subprocess.run(["bash", "-e", "-c", script], cwd=tmp_path, env=amb, check=True, capture_output=True, text=True)
    return dict(l.split("=", 1) for l in env_arq.read_text().splitlines() if "=" in l)


def test_lote_esperando_pre_teste_pequeno_so_na_parte_1(tmp_path):
    """24/12/2026 20h: 43 PRs `pronto`; as partes do lote esperavam 25–40 min atrás dos pré-testes. Com lote esperando
    máquina, a parte 1 roda tudo e as partes 2 e 3 saem antes da instalação."""
    assert _passo_afetados(tmp_path, "1/3", 40, 2, 0) == {"PRE_PARTE": "1/1"}
    (tmp_path / "b").mkdir()
    assert _passo_afetados(tmp_path / "b", "2/3", 40, 2, 0) == {"PULAR": "1"}


def test_lote_esperando_pre_teste_grande_fica_leve(tmp_path):
    """Suíte inteira afetada e lote esperando: só os de sempre e os testes do PR, todos na parte 1."""
    assert _passo_afetados(tmp_path, "1/3", 1800, 1, 0) == {"PRE_PARTE": "1/1"}
    assert (tmp_path / "afetados.txt").read_text().split() == ["tests/test_sempre.py"]


def test_sem_lote_esperando_pre_teste_como_antes(tmp_path):
    assert _passo_afetados(tmp_path, "2/3", 40, 0, 0) == {}
    (tmp_path / "b").mkdir()
    assert _passo_afetados(tmp_path / "b", "2/3", 1800, 0, 0) == {"PYTEST_N": "3", "MUITOS_AFETADOS": "1"}


def test_mais_de_150_afetados_tambem_em_duas_metades(tmp_path):
    """29/12/2026 (#2953): 295 arquivos afetados, com os testes de ligação por elementos finitos; 4 processos passaram dos
    15 GB e o runner caiu. Pré-teste médio também roda com 3 processos e em duas metades; até 150 arquivos, como antes."""
    for i, (linhas, espera, sai) in enumerate(((295, 0, {"PYTEST_N": "3", "MUITOS_AFETADOS": "1"}), (150, 0, {}),
                                               (295, 2, {"PYTEST_N": "3", "MUITOS_AFETADOS": "1"}))):
        (tmp_path / str(i)).mkdir()
        assert _passo_afetados(tmp_path / str(i), "1/3", linhas, espera, 0) == sai


def test_parte_pulada_nao_instala_nem_testa():
    texto = (RAIZ / ".github" / "workflows" / "testes.yml").read_text(encoding="utf-8")
    pre = texto.split("\n  pre-teste:\n", 1)[1].split("\n  fila-pr:\n", 1)[0]
    depois = pre.split("      - name: bibliotecas do Qt e do OpenGL\n", 1)[1]
    passos = depois.split("\n      - ")
    assert all("env.PULAR != '1'" in p for p in passos[1:]), [p.splitlines()[0] for p in passos if "PULAR" not in p]
    assert 'export CI_PARTE="$PRE_PARTE"' in pre


# --- lote empilhado sobre um lote de baixo que acabou sem passar (01/01/2027) ---------------------------------------
def test_empilhado_sobre_lote_de_baixo_cortado_nao_segura_a_fila():
    """01/01/2027: o lote das 22h02 (#2987, #2992) foi cortado nos 55 min às 23h03; o empilhado das 22h55 em cima dele
    nunca mescla, e a fila esperava ele acabar para montar o lote seguinte."""
    baixo = _rodada(10, "cancelled", criada="2027-01-01T22:02:00Z", titulo="fila lote #1@a,#2@b")
    cima = _rodada(11, None, status="in_progress", criada="2027-01-01T22:55:00Z", titulo="fila lote #3@c sobre #1@a,#2@b")
    api = ApiFalsa([], em_curso=[baixo, cima])
    assert fila.lote_de_baixo_morto(api, fila.ler_lote("#1@a,#2@b"))
    assert fila.lotes_em_curso(api, None) == []


def test_empilhado_sobre_lote_de_baixo_rodando_ou_verde_continua_em_curso():
    for conclusao, status in ((None, "in_progress"), ("success", "completed")):
        baixo = _rodada(10, conclusao, status=status, criada="2027-01-01T22:02:00Z", titulo="fila lote #1@a,#2@b")
        cima = _rodada(11, None, status="in_progress", criada="2027-01-01T22:55:00Z",
                       titulo="fila lote #3@c sobre #1@a,#2@b")
        api = ApiFalsa([], em_curso=[baixo, cima])
        assert not fila.lote_de_baixo_morto(api, fila.ler_lote("#1@a,#2@b"))
        assert cima in fila.lotes_em_curso(api, None)
