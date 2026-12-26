"""LP.10b: posição das RPUs, erro grave (regras do Eng. Rodrigo, 07/12/2026; `protensao_lajes.posicao_das_rpus`).

- RPUs da mesma direção não se sobrepõem (encostadas pode; as das duas direções se cruzam sempre e não contam).
- A RPU não sai da laje: pode passar por aberturas e shafts, mas não atravessar um fechamento de bordo (seria passar
  sobre o vazio). Região = união dos contornos externos das lajes, das vigas e dos pilares, folga de 2 cm.

Oráculos à mão: faixa da RPU central = linha ± largura/2; áreas de retângulos.
"""
from __future__ import annotations

from estructo.modelo import ERRO, Edificio, Pavimento, Projeto, validar
from estructo.modelo import elementos as el
from estructo.modelo import protensao_lajes as pl


def _ret(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _pav(*lajes, vigas=()):
    pav = Pavimento("Tipo", 3.0, 3.0, "Tipo")
    pav.protendido = True
    pav.lajes = [el.Laje(f"L{k}", contorno=c, espessura=0.20) for k, c in enumerate(lajes, start=1)]
    pav.vigas = list(vigas)
    return pav


def _rpu(pav, nome, a, b, largura, direcao="Principal"):
    r = pl.RegiaoProtensaoUniforme(nome=nome, pontos=[a, b], largura=largura, direcao=direcao)
    pav.rpus.append(r)
    return r


def _ids(pav):
    return [i for i, _t in pl.posicao_das_rpus(pav)]


def test_rpu_atravessa_lajes_vizinhas_e_vai_ate_a_face_da_viga_de_borda():
    """L1 e L2 encostadas em x = 5 (eixo da viga interna); viga de borda de 20 cm no eixo y = 4 (face em 4,10): a faixa
    y 2,9…4,1 cabe pela viga."""
    viga = el.Viga("V1", b=0.20, pontos=[(0.0, 4.0), (10.0, 4.0)])
    pav = _pav(_ret(0, 0, 5, 4), _ret(5, 0, 10, 4), vigas=[viga])
    _rpu(pav, "RPU 1", (0.0, 2.0), (10.0, 2.0), 2.0)
    _rpu(pav, "RPU 2", (0.0, 3.5), (10.0, 3.5), 0.4, direcao="Secundária")
    assert pl.posicao_das_rpus(pav) == []


def test_rpu_que_passa_do_bordo_e_erro():
    """Ponta 1 m além do bordo x = 10: 1 × 2 = 2 m² fora (menos a folga de 2 cm: 0,98 × 2 = 1,96 m²)."""
    pav = _pav(_ret(0, 0, 10, 4))
    r = _rpu(pav, "RPU 1", (0.0, 2.0), (11.0, 2.0), 2.0)
    erros = pl.posicao_das_rpus(pav)
    assert [i for i, _t in erros] == [r.id] and "1.96 m²" in erros[0][1] and "sai da laje" in erros[0][1]


def test_rpu_sobre_recorte_de_bordo_e_erro_mas_sobre_shaft_nao():
    """L1 (0…4) e L2 (6…10) com o vazio entre elas (recorte de bordo): a RPU que atravessa é erro (2 × 2 = 4 m² menos
    as folgas: 1,96 × 2 = 3,92 m²). Laje única com um shaft (furo e abertura) no caminho: passa."""
    pav = _pav(_ret(0, 0, 4, 4), _ret(6, 0, 10, 4))
    _rpu(pav, "RPU 1", (0.0, 2.0), (10.0, 2.0), 2.0)
    assert "3.92 m²" in pl.posicao_das_rpus(pav)[0][1]
    pav = _pav(_ret(0, 0, 10, 4))
    pav.lajes[0].furos = [_ret(4, 1, 6, 3)]
    pav.aberturas = [el.Abertura("S1", contorno=_ret(4, 1, 6, 3))] if hasattr(el, "Abertura") else []
    _rpu(pav, "RPU 1", (0.0, 2.0), (10.0, 2.0), 2.0)
    assert pl.posicao_das_rpus(pav) == []


def test_rpus_da_mesma_direcao_sobrepostas_sao_erro_encostadas_e_cruzadas_nao():
    """Faixas y 0…2 e y 1…3 em 10 m: 1 × 10 = 10 m² em comum → erro na segunda. Encostadas (y 0…2 e 2…4) e a RPU da
    outra direção cruzando: sem erro."""
    pav = _pav(_ret(0, 0, 10, 4))
    _rpu(pav, "RPU 1", (0.0, 1.0), (10.0, 1.0), 2.0)
    r2 = _rpu(pav, "RPU 2", (0.0, 2.0), (10.0, 2.0), 2.0)
    erros = pl.posicao_das_rpus(pav)
    assert [i for i, _t in erros] == [r2.id] and "10.00 m²" in erros[0][1]
    pav.rpus[1].pontos = [(0.0, 3.0), (10.0, 3.0)]
    _rpu(pav, "RPU 3", (5.0, 0.0), (5.0, 4.0), 2.0, direcao="Secundária")
    assert pl.posicao_das_rpus(pav) == []


def test_erro_grave_na_consistencia_e_na_validacao_do_projeto():
    """O erro entra na consistência do editor (bloqueia o detalhamento) e na validação do projeto como ERRO (impede o
    processamento)."""
    pav = _pav(_ret(0, 0, 10, 4))
    r = _rpu(pav, "RPU 1", (0.0, 2.0), (11.0, 2.0), 2.0)
    assert any(g == ERRO and i == r.id and "sai da laje" in t for g, i, t in pl.consistencia(pav))
    ed = Edificio("E", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"), pav])
    problemas = validar(Projeto(edificios=[ed]), documentos=False)
    assert any(p.severidade == ERRO and "sai da laje" in p.mensagem and p.caminho.endswith("rpus[0]")
               for p in problemas)
