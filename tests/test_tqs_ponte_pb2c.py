"""PB.2c: correções da rodada PB.2b no TQS V26 (05/12/2026).

- Casos do usuário EST5/EST6 não voltaram no volta.json: a lista de casos adicionais do TQS veio vazia com o
  edifício aberto pela API → a leitura procura também os prefixos «EST<k>» que a ponte cria.
- A pasta da ida só levava o montar_no_tqs.py: sem o janelas.py a montagem quebrava; sem o ler_do_tqs.py a volta não
  era gravada → a pasta leva os três, e o montar segue sem a vigia (com aviso) numa pasta antiga.
"""
from __future__ import annotations

import warnings

from tests.test_tqs_ponte_volta_pb3 import RAIZ, _Cargas, lt, mt


class _CargasSemLista(_Cargas):
    """O TQS da rodada: GetLoad acha o caso pelo prefixo, mas a contagem de adicionais vem 0."""

    def GetAdditionalCasesNumber(self):
        return 0

    def GetLoad(self, p):
        if p in self.casos:
            return self.casos[p]
        return self.GetLoadInexistente()          # prefixo indefinido: istat ≠ 0


def test_casos_do_usuario_voltam_pelo_prefixo_mesmo_sem_a_lista_do_tqs():
    c = _CargasSemLista()
    for k in (5, 6, 8):                            # EST7 apagado à mão: a procura tolera um buraco
        c.SetLoad(f"EST{k}", f"Caso {k}", 0, 0, 0, 0, 1.0, 1, 1.4, 0, 0, 0, 1, 1, 1)
    assert lt.prefixos_adicionais(c) == ["EST5", "EST6", "EST8"]
    assert lt.prefixos_adicionais(_CargasSemLista()) == []


def test_procura_tem_teto_se_o_tqs_nao_marcar_o_prefixo_indefinido():
    class Sempre(_Cargas):
        def GetLoad(self, p):
            return ("", 0, 0, 0, 0, 1.0, 1, 1.4, 0, 0, 0, 1, 1, 0)     # istat 0 para qualquer prefixo
    assert len(lt.prefixos_adicionais(Sempre())) == 101


def test_lista_do_tqs_e_prefixos_est_sem_repetir():
    c = _Cargas()
    c.CreateLoad("EST5")
    c.SetLoad("EST5", "Paredes", 0, 0, 0, 0, 1.0, 1, 1.4, 0, 0, 0, 1, 1, 1)
    c.CreateLoad("VENTX")
    c.SetLoad("VENTX", "Do usuário no TQS", 1, 0, 0, 0, 0.0, 1, 1.4, 0.6, 0.3, 0.0, 1, 1, 1)
    assert lt.prefixos_adicionais(c) == ["EST5", "VENTX"]


def test_ler_do_tqs_compila_sem_aviso_de_escape():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        compile((RAIZ / "tools" / "tqs_ponte" / "ler_do_tqs.py").read_text(encoding="utf-8"), "ler_do_tqs.py", "exec")


def test_arquivos_da_ponte_existem():
    from estructo_ui.comandos_modelador import ARQUIVOS_DA_PONTE
    assert all((RAIZ / "tools" / "tqs_ponte" / a).is_file() for a in ARQUIVOS_DA_PONTE)


def test_montar_sem_o_janelas_ao_lado_segue_sem_a_vigia(monkeypatch, capsys):
    import builtins
    original = builtins.__import__

    def sem_janelas(nome, *a, **k):
        if nome == "janelas":
            raise ImportError(nome)
        return original(nome, *a, **k)

    monkeypatch.setattr(builtins, "__import__", sem_janelas)
    with mt._vigia(None) as vigia:
        pass
    assert vigia.fechadas == [] and "janelas.py não está" in capsys.readouterr().out
