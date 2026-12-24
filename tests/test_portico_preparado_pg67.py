"""PG.67 (24/12/2026): o pórtico grande resolvido sem o snapshot na memória. Oráculo: o `resolver_snapshot` de cada caso, bit a
bit, depois de o preparado ir e voltar por pickle (é assim que ele vai ao outro processo)."""
import gc
import pickle
import weakref
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
import scipy.sparse as sp

from estructo.analitico import contrato as ct
from estructo.analitico import vtn as vt
from estructo.analitico.solver import casos as cs
from estructo.analitico.solver import nucleo as nu
from estructo.analitico.solver import snapshot as ss
from tests.test_casos_juntos_pg60 import _iguais, portico  # noqa: F401 (fixture)


def _grupos(snap):
    conjuntos = {}
    for c in snap.casos:
        conjuntos.setdefault(c.conjunto_id, []).append(c.id)
    return list(conjuntos.values())


def test_preparado_por_pickle_igual_bit_a_bit(portico):  # noqa: F811
    eixos = None
    for casos in _grupos(portico):
        preparado = pickle.loads(pickle.dumps(cs.preparar(portico, casos, minimo=0)))
        prontos = cs.resolver_preparados(preparado, eixos)
        assert list(prontos) == casos
        for c in casos:
            _iguais(prontos[c], ss.resolver_snapshot(portico, c))
            assert eixos is None or prontos[c].eixos is eixos          # os dois conjuntos dividem os eixos
        eixos = prontos[casos[0]].eixos
    assert len(_grupos(portico)) == 2


def test_preparado_nao_segura_o_snapshot(portico):  # noqa: F811
    copia = pickle.loads(pickle.dumps(portico))
    preparado, marca = cs.preparar(copia, _grupos(copia)[0], minimo=0), weakref.ref(copia)
    del copia
    gc.collect()
    assert preparado is not None and marca() is None


def test_o_que_foge_do_comum_nao_se_prepara(portico):  # noqa: F811
    b = next(b for b in portico.barras if b.tipo != "elo_rigido")
    fora = ct.CargaBarra("r", "Vazio", b.id, (0.0, 0.0, -1.0), (), (0.0, 99.0))
    assert cs.preparar(replace(portico, cargas=(*portico.cargas, fora)), ["Todas", "Vazio"], minimo=0) is None
    quente = replace(portico, deformacoes_impostas=(ct.DeformacaoImposta("d", "Vazio", b.id, 1e-4, (0.0, 0.0, 0.0), ()),))
    assert cs.preparar(quente, ["Todas", "Vazio"], minimo=0) is None
    assert cs.preparar(quente, ["Todas"], minimo=0) is not None
    assert cs.preparar(portico, ["Todas"]) is None                      # modelo pequeno
    assert cs.preparar(portico, []) is None


def test_etapas_com_os_grupos_preparados(monkeypatch, tmp_path):
    """O caminho dos pórticos grandes de ponta a ponta (preparar, resolver, juntar), com um modelo pequeno."""
    from estructo.aplicacoes import portico_em_etapas as pe
    from tests.test_grelha_cobertura_obra2_vi10b3l import _transicao
    from tests.test_portico_em_etapas_pg58 import _nos_dois_caminhos
    proj, ed, *_ = _transicao()
    feitos = []
    for f in (cs.preparar, cs.separar):
        monkeypatch.setattr(f, "__kwdefaults__", {"minimo": 0})

    class Aqui(pe._Etapas):                                              # as etapas neste processo, para ver os passos
        def __call__(self, etapa, *args):
            return self._rodar(etapa, *args)

        def _rodar(self, etapa, *args):
            from estructo.vigas import processamento as pv
            monkeypatch.setattr(pv, "_PROJETO_DO_PROCESSO", self.projeto)
            feitos.append(etapa.__name__)
            return etapa(self.edificio_id, *args)

        def partes(self, volta, feitas, nomes, prefixo):
            faltam = [n for n in nomes if n not in feitas]
            self(pe._preparar, volta, faltam, prefixo)
            for n in faltam:
                assert pe._ler(pe._grupo(prefixo + n, 0))[0] is not None
                self(pe._resolver, volta, n, prefixo + n)
                feitas[n] = prefixo + n
    monkeypatch.setattr(pe, "_Etapas", Aqui)
    p = _nos_dois_caminhos(proj, ed, True, tmp_path, monkeypatch)
    assert feitos.count("_resolver") == 5 and feitos[-1] == "_juntar"
    eixos = [r.eixos for par in ((p[0], p[1]), p.enrijecido, p.vtn) for r in par[1].values()]
    assert all(e is eixos[0] for e in eixos)


def test_mecanismo_da_etapa_diz_onde_esta(monkeypatch, tmp_path, portico):  # noqa: F811
    from estructo.aplicacoes import portico_em_etapas as pe
    from estructo.vigas import processamento as pv
    solto = replace(portico, vinculos=())
    for f in (cs.preparar, cs.separar):
        monkeypatch.setattr(f, "__kwdefaults__", {"minimo": 0})
    monkeypatch.setattr(pv, "_PROJETO_DO_PROCESSO", SimpleNamespace(edificios=[SimpleNamespace(id="e")]))
    volta, saida = str(tmp_path / "volta"), str(tmp_path / "p-principal")
    pe._gravar(volta, ((solto, None, []), None))
    pe._preparar("e", volta, [pe.PRINCIPAL], str(tmp_path / "p-"))
    with pytest.raises(ss.MecanismoLocalizado) as erro:
        pe._resolver("e", volta, pe.PRINCIPAL, saida)
    with pytest.raises(nu.Mecanismo) as antes:
        ss.resolver_snapshot(solto, vt.grupos_de_casos(solto)[0][1][0])
    assert str(erro.value) == str(antes.value) and erro.value.locais == antes.value.locais


def test_caso_com_temperatura_e_hiperestatico_sem_mulaxi(monkeypatch, tmp_path, portico):  # noqa: F811
    """O caso que foge do comum vai resolvido, sem tirar os outros do grupo do caminho novo; o hiperestático vai no grupo sem o
    MULAXI, com o hash do principal."""
    from estructo.analitico import combinacoes as cm
    from estructo.aplicacoes import portico_em_etapas as pe
    from estructo.vigas import processamento as pv
    b = next(b for b in portico.barras if b.tipo != "elo_rigido")
    hiper = min(vt.CASOS_SEM_MULAXI)
    barras = tuple(replace(x, modificadores=tuple((c, (5.0, *m[1:]) if c == vt.CONJUNTO else m) for c, m in x.modificadores))
                   if x.origem and x.origem[0].motivo in vt.MOTIVOS_PILAR else x for x in portico.barras)
    snap = ct.com_hash(replace(
        portico, barras=barras, casos=(*portico.casos, ct.CasoAnalise(hiper, vt.CONJUNTO, "protensão")),
        engastamentos=(*portico.engastamentos, ct.EngastamentoBarra("hp", hiper, b.id, (0.0, 3.0, 0.0), ())),
        parametros=(*(p for p in portico.parametros if p.chave != vt.CRITERIO_HIPERESTATICO),
                    ct.Parametro(vt.CRITERIO_HIPERESTATICO, 1.0, "teste")),
        deformacoes_impostas=(ct.DeformacaoImposta("d", "Vazio", b.id, 1e-4, (0.0, 0.0, 0.0), ()),)))
    assert vt.sem_mulaxi_para_resolver(snap) is not None and [s for s, _ids in vt.grupos_de_casos(snap)].count(True) == 1
    for f in (cs.preparar, cs.separar):
        monkeypatch.setattr(f, "__kwdefaults__", {"minimo": 0})
    monkeypatch.setattr(pv, "_PROJETO_DO_PROCESSO", SimpleNamespace(edificios=[SimpleNamespace(id="e")]))
    volta, saida = str(tmp_path / "volta"), str(tmp_path / "p-principal")
    pe._gravar(volta, ((snap, None, []), None))
    pe._preparar("e", volta, [pe.PRINCIPAL], str(tmp_path / "p-"))
    preparado, resolvidos = pe._ler(pe._grupo(saida, 0))
    assert list(resolvidos) == ["Vazio"] and "Todas" in preparado[1] and "Vazio" not in preparado[1]
    pe._resolver("e", volta, pe.PRINCIPAL, saida)
    hash_, prontos = pe._ler(saida)
    esperado = cm.resolver_casos(snap)
    assert hash_ == snap.hash and list(prontos) == list(esperado)
    for c in esperado:
        _iguais(prontos[c], esperado[c])
    assert not list(tmp_path.glob("*.grupo*"))


def test_caso_articulado_vai_noutro_grupo(portico):  # noqa: F811
    """PRE.6a (#2144): o caso resolvido com as pontas da viga articuladas tem outra matriz no mesmo conjunto de rigidez."""
    vigas = [b.id for b in portico.barras if b.tipo != "elo_rigido" and b.origem[0].motivo == "trecho_viga"][:4:2]
    snap = ct.com_hash(replace(
        portico, barras=tuple(replace(b, rotula_caso_i=True) if b.id in vigas else b for b in portico.barras),
        casos=tuple(replace(c, articulado=c.id == "Todas") for c in portico.casos)))
    grupos = [ids for _sem, ids in vt.grupos_de_casos(snap)]
    assert ["Todas"] in grupos and len(grupos) == len(vt.grupos_de_casos(portico)) + 1
    um_a_um = cs.ResolvedorDeCasos(minimo=0)
    for ids in grupos:
        prontos = cs.resolver_preparados(pickle.loads(pickle.dumps(cs.preparar(snap, ids, minimo=0))))
        for c in ids:
            _iguais(prontos[c], ss.resolver_snapshot(snap, c))
            _iguais(um_a_um(snap, c), prontos[c])
    assert any(ss.resolver_snapshot(snap, "Todas").esforcos[b] != ss.resolver_snapshot(portico, "Todas").esforcos[b] for b in vigas)


def test_pivos_da_lu_nao_deixam_a_copia():
    n = 400
    k = sp.diags([-1.0, 2.0 + 1e-3, -1.0], [-1, 0, 1], shape=(n, n)).tocsc()
    lu, outra, b = nu._lu_simetrica(k), nu._lu_simetrica(k), np.arange(n, dtype=float)
    esperado, x = outra.U.diagonal(), outra.solve(b)
    assert nu.pivos_da_lu(lu).tobytes() == esperado.tobytes()
    assert lu.L.data.size == lu.U.data.size == lu.L.indices.size == lu.U.indices.size == 0
    assert lu.solve(b).tobytes() == x.tobytes()
