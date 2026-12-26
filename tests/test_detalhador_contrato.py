"""Item 9 da revisão de otimização (24/11/2026): contrato único de detalhador e «Igualar elementos similares» nas vigas.

Caso: térreo com três vigas biapoiadas de 5 m entre pilares 20 × 20 que nascem na fundação, sem peso próprio:
V1 em y = 0 e V2 em y = 4, ambas 20 × 50 com 10 kN/m, e V3 em y = 8, 20 × 60 com 10 kN/m. Oráculo: V1 e V2 são a
mesma viga (mesma seção, vão, apoios e carga; a grelha é simétrica e sem laje), então têm o mesmo detalhe e podem ser
igualadas; V3 tem outra altura, então não entra no grupo. Regra da igualação (Eng. Rodrigo, 21/11/2026): por padrão
nada é igualado; igualadas, a primeira sai como «V1=V2» com multiplicador 2 e a outra com a tarja.
"""
from __future__ import annotations

import sys
from pathlib import Path

from estructo.aplicacoes import detalhar as dt
from estructo.aplicacoes import igualar as igl
from estructo.desenho import tarja_igualado as tarja
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el

sys.path.insert(0, str(Path(__file__).parent))
from test_grelha_pavimento import _pilar  # noqa: E402


def _caso():
    ed = Edificio("Igualar vigas", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                              Pavimento("Térreo", 3.0, 3.0, "Tipo")])
    proj = Projeto(edificios=[ed])
    fund, ter = ed.pavimentos
    k = 0
    for n, (y, h) in enumerate(((0.0, 0.50), (4.0, 0.50), (8.0, 0.60)), start=1):
        for x in (0.0, 5.0):
            k += 1
            _pilar(ed, f"P{k}", x, y, fund, fund)
        v = el.Viga(f"V{n}", b=0.20, h=h, pontos=[(0.0, y), (5.0, y)], sem_peso_proprio=True)
        v.cargas.append(el.CargaAplicada(valor=10.0, descricao="parede"))
        ter.vigas.append(v)
    return proj, ed, ter


def test_todo_tipo_tem_detalhador_e_as_vistas_vem_do_registro():
    assert dt.TIPOS == tuple(dt.DETALHADORES)
    for t, d in dt.DETALHADORES.items():
        assert d.tipo == t and d.rotulo == dt.ROTULOS[t] and set(d.detalhes) == dt.DETALHES_DO_TIPO[t]
        assert set(d.igualaveis) <= {a for _doc, a in d.detalhes}
    assert igl.TIPO_DO_DETALHE == {"pilar": "pilares", "pilar_lance": "pilares", "bloco": "blocos",
                                   "sapata": "sapatas", "viga": "vigas"}


def test_tipo_sem_igualacao_recusa():
    proj, ed, _ter = _caso()
    for tipo in ("lajes", "muros", "escadas", "puncao", "xyz"):
        try:
            igl.chaves(proj, ed, tipo)
        except ValueError as erro:
            assert "sem igualação" in str(erro)
        else:
            raise AssertionError(tipo)


def test_vigas_iguais_igualadas_com_desfazer():
    proj, ed, ter = _caso()
    docs, _ = dt.gerar(proj, ed, ("vigas",))
    assert [(d.nome, d.multiplicador) for d in docs] == [("V1", 1), ("V2", 1), ("V3", 1)]
    chaves = igl.chaves(proj, ed, "vigas")
    v1, v2, v3 = ter.vigas
    assert chaves[v1.id] == chaves[v2.id] != chaves[v3.id]
    hist = cmd.Historico(proj)
    hist.executar(igl.diferenca(proj, ed, "vigas"))
    assert (v1.igualado, v2.igualado, v3.igualado) == (v1.id, v1.id, "")
    docs, avisos = dt.gerar(proj, ed, ("vigas",))
    assert [a for a in avisos if "igualada" in a] == []
    assert [(d.nome, d.multiplicador, tarja.tem_tarja(d)) for d in docs] == [
        ("V1=V2", 2, False), ("V2", 1, True), ("V3", 1, False)]
    hist.desfazer()
    assert v1.igualado == v2.igualado == ""


def test_viga_igualada_que_mudou_sai_no_detalhe_proprio_com_aviso():
    proj, ed, ter = _caso()
    cmd.Historico(proj).executar(igl.diferenca(proj, ed, "vigas"))
    v2 = ter.vigas[1]
    v2.cargas[0].valor = 30.0
    docs, avisos = dt.gerar(proj, ed, ("vigas",))
    assert [(d.nome, tarja.tem_tarja(d)) for d in docs] == [("V1", False), ("V2", False), ("V3", False)]
    assert any("V2: igualada, mas não tem mais o mesmo detalhe" in a for a in avisos)


def test_assinatura_troca_so_o_nome_inteiro():
    from estructo.desenho import documento as dd
    a = dd.DocumentoDesenho(nome="V1", escala=50, aplicacao={"tipo": "viga", "nota": "V1 apoiada em V12"})
    b = dd.DocumentoDesenho(nome="V3", escala=50, aplicacao={"tipo": "viga", "nota": "V3 apoiada em V12"})
    c = dd.DocumentoDesenho(nome="V3", escala=50, aplicacao={"tipo": "viga", "nota": "V3 apoiada em V32"})
    assert dt.assinatura_documento(a, "V1") == dt.assinatura_documento(b, "V3")
    assert dt.assinatura_documento(a, "V1") != dt.assinatura_documento(c, "V3")
