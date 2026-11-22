"""«Igualar elementos similares» (pedido do Eng. Rodrigo, 21/11/2026, thread «Fluxo completo blocos»): por padrão
nada é igualado; o botão do editor de armaduras junta os blocos, sapatas e pilares com a mesma geometria e armação, até
5 por grupo, na ordem natural dos nomes; os igualados ficam com o detalhe próprio e a tarja «Elemento IGUALADO»."""
import math
import sys
from pathlib import Path

from estructo.aplicacoes import detalhar as dt
from estructo.aplicacoes import igualar as igl
from estructo.desenho import documento as dd
from estructo.desenho import tarja_igualado as tarja
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.modelo import comandos as cmd
from estructo.modelo import igualacao as ig

sys.path.insert(0, str(Path(__file__).parent))


def test_grupos_de_ate_5_na_ordem_natural():
    nomes = {f"i{k}": f"B{k}" for k in range(1, 13)}
    chaves = {f"i{k}": ("a" if k <= 7 else "b" if k <= 8 else "c") for k in range(1, 13)}
    # 7 iguais «a»: B1..B5 e B6=B7; «b» sozinho (B8) não forma grupo; «c»: B9..B12 (B10 depois de B9, não de B1)
    assert ig.grupos(chaves, nomes) == [["i1", "i2", "i3", "i4", "i5"], ["i6", "i7"], ["i9", "i10", "i11", "i12"]]


def _caso():
    from test_fatia_pilar_2 import caso
    return caso()


def test_padrao_sem_igualar_e_o_botao_iguala_pilares_e_sapatas_com_desfazer():
    proj, ed = _caso()
    docs, _ = dt.gerar(proj, ed, ("pilares", "sapatas"))
    assert [(d.nome, d.multiplicador) for d in docs] == [("P1", 1), ("P2", 1), ("S1", 1), ("S2", 1)]
    hist = cmd.Historico(proj)
    for tipo in ("pilares", "sapatas"):
        hist.executar(igl.diferenca(proj, ed, tipo))
    docs, avisos = dt.gerar(proj, ed, ("pilares", "sapatas"))
    assert avisos == []
    assert [(d.nome, d.multiplicador, tarja.tem_tarja(d), d.aplicacao.get("igualado_em")) for d in docs] == [
        ("P1=P2", 2, False, None), ("P2", 1, True, "P1=P2"), ("S1=S2", 2, False, None), ("S2", 1, True, "S1=S2")]
    hist.desfazer()
    hist.desfazer()
    assert all(getattr(x, "igualado") == "" for x in ed.pilares + [s for p in ed.pavimentos for s in p.sapatas])


def test_igualado_que_mudou_sai_no_detalhe_proprio_com_aviso():
    proj, ed = _caso()
    cmd.Historico(proj).executar(igl.diferenca(proj, ed, "sapatas"))
    s2 = next(s for p in ed.pavimentos for s in p.sapatas if s.nome == "S2")
    cmd.Historico(proj).executar(cmd.alterar(ed, s2.id, altura=s2.altura + 0.10))
    docs, avisos = dt.gerar(proj, ed, ("sapatas",))
    assert [(d.nome, tarja.tem_tarja(d)) for d in docs] == [("S1", False), ("S2", False)]
    assert any(a.startswith("Sapatas e vigas alavanca: S2: igualada, mas") for a in avisos)


def test_tarja_na_diagonal_do_desenho():
    doc = dd.DocumentoDesenho(nome="B2", escala=25)
    doc.objetos.append(dd.ObjetoDesenho(primitiva=Primitiva("Polilinha", [(0, 0), (4, 0), (4, 3), (0, 3)], True)))
    assert tarja.tarjar(doc, "B1=B2") and not tarja.tarjar(doc, "B1=B2")      # uma vez só
    faixa, texto = [o for o in doc.objetos if o.nivel == tarja.N_TARJA]
    # diagonal 5 m, de baixo à esquerda para cima à direita; faixa 16 % da diagonal, passando 6 % de cada ponta
    assert math.isclose(texto.anotacao.angulo, math.atan2(3, 4))
    assert texto.anotacao.texto == "Elemento IGUALADO" and doc.aplicacao["igualado_em"] == "B1=B2"
    xs = [p[0] for p in faixa.primitiva.pontos]
    meio_comp = 5 * 0.56
    assert math.isclose(max(xs), 2 + meio_comp * 0.8 + 0.4 * 0.6) and doc.nivel(tarja.N_TARJA).nome == "Tarja IGUALADO"
