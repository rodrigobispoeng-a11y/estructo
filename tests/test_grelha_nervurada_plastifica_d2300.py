"""VI.11g (D-2300, 14/12/2026): na planta com laje nervurada ou treliçada, a maciça não tem a ponta plastificada sobre as
vigas, como o .GRE do TQS V26.

O TQS gera a grelha da planta que tem nervurada ou treliçada com os critérios do NERVURA.DAT, cuja linha 15 («(0) Nao
plastifica (1) plastifica extremos das barras») é 0 de fábrica; a do LAJEPLAN.DAT (planta só de maciças) é 1. No
FOR0004M.GRE do Piso 2 da obra-padrão (L1/L2 treliçadas, L9 nervurada, L3–L8 e L10 maciças de 12 cm) as únicas barras
de 0,01 m são as pontas das vigotas (I/200); as maciças chegam ao eixo das vigas com a seção da laje (seção 22). No
Tipo (só maciças) toda linha tem a ponta de 0,01 m com I/40.

Caso: o de test_grelha_pavimento (maciça L1 4,00 × 2,50 com vigas 20 × 50 no contorno), mais uma treliçada L2 ao lado
(4,00 a 7,00 em x), e a ponta de 1 cm fixada no projeto. Oráculo à mão, no trecho da face ao eixo L = 0,10 m:
- planta nervurada (padrão): ponta com a inércia da laje, fator 1;
- `grelha_nervurada_plastifica_extremos` = 1 (como antes): f_eq = L / ((L − c) + 40·c) = 0,10 / (0,09 + 0,40) = 0,204082
  (flexibilidades em série sob momento constante; Ghali, Neville e Brown, *Structural Analysis*, 6.ª ed., cap. 6);
- sem a treliçada (planta só de maciças) o G12 vale como antes: 0,204082.
"""
from __future__ import annotations

import pytest
from test_grelha_pavimento import _caso, _de_tipo, _gerar

from estructo import criterios as cr
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura

pytestmark = pytest.mark.usefixtures("viga_apoiada_rotula_antes_d2302", "ponta_equivalente_antes_d2303")   # D-2302/D-2303: oráculos da regra anterior

F_EQ = 0.10 / 0.49


def _com_trelicada(nervurada_plastifica=None):
    proj, ed, cob, laje = _caso()
    proj.criterios.append(Criterio("grelha_comprimento_plastificado", 0.01, "edifício", ed.id))
    if nervurada_plastifica is not None:
        proj.criterios.append(Criterio("grelha_nervurada_plastifica_extremos", nervurada_plastifica, "edifício", ed.id))
    for nome, pts in (("V5", [(4.0, 0.0), (7.0, 0.0)]), ("V6", [(4.0, 2.5), (7.0, 2.5)]),
                      ("V7", [(7.0, 0.0), (7.0, 2.5)])):
        cob.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    forma = FormaNervura("TR12", "Teste", "unidirecional", 0.12, 0.42, 0.30, 0.33)
    cob.lajes.append(el.Laje("L2", tipo="Treliçada", contorno=[(4.0, 0.0), (7.0, 0.0), (7.0, 2.5), (4.0, 2.5)],
                             espessura=0.16, nervura=el.NervuraLaje(forma, 0.04, 0.0, 0.0)))
    return proj, ed, cob, laje


def _fatores_da_macica(s, laje):
    tocos = [b for b in _de_tipo(s, "grelha_laje")
             if b.origem[0].motivo.endswith("_plastificada") and b.origem[0].elemento_id == laje.id]
    assert tocos
    return sorted({round(dict(b.modificadores)["grelha"][1], 6) for b in tocos})


def test_padrao_nao_plastifica_como_o_nervura_dat():
    proj, ed, _cob, _laje = _caso()
    assert cr.valor_efetivo("grelha_nervurada_plastifica_extremos", proj.criterios, ed.norma,
                            edificio=ed.id).valor == 0.0


def test_macica_na_planta_com_trelicada_sem_ponta_plastificada():
    proj, ed, cob, laje = _com_trelicada()
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert _fatores_da_macica(s, laje) == pytest.approx([1.0])


def test_criterio_ligado_plastifica_como_antes():
    proj, ed, cob, laje = _com_trelicada(nervurada_plastifica=1.0)
    s = _gerar(proj, ed, cob)
    assert _fatores_da_macica(s, laje) == pytest.approx([F_EQ], abs=1e-6)


def test_planta_so_de_macicas_segue_com_o_g12():
    proj, ed, cob, laje = _caso()
    proj.criterios.append(Criterio("grelha_comprimento_plastificado", 0.01, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert _fatores_da_macica(s, laje) == pytest.approx([F_EQ], abs=1e-6)


def test_importacao_le_a_linha_do_nervura_dat(tmp_path):
    """NERVURA.DAT sintético no formato do TQS (cp1252, valor e descrição); linha 15 com 1 → critério 1."""
    from estructo.tqs.criterios_pasta import ler_criterios_modelo
    linhas = [("30.00", "Comprimento minimo de barra"),
              ("1", "(0) Nao plastifica (1) plastifica extremos das barras"),
              (".01", "Comprimento da ponta plastificada")]
    (tmp_path / "NERVURA.DAT").write_bytes("".join(f"{v:>10}\t\t{d}\r\n" for v, d in linhas).encode("cp1252"))
    r = ler_criterios_modelo(tmp_path)
    assert r.valores["grelha_nervurada_plastifica_extremos"] == (1.0, "NERVURA.DAT")
    assert "grelha_ponta_plastificada_pilar_g11" not in r.valores    # a linha do LAJEPLAN.DAT é outra


def _nervura_dat(tmp_path, chave: str, divisor: str):
    linhas = [("1", "(0) Nao plastifica (1) plast s/ pilares no meio da laje"),
              ("100.00", "Comprimento maximo de barra (cm)"),
              (chave, "(0) Padrão (1) Divisor especial plast laje treliçada"),
              (divisor, "Divisor especial plast laje treliçada")]
    (tmp_path / "NERVURA.DAT").write_bytes("".join(f"{v:>10}\t\t{d}\r\n" for v, d in linhas).encode("cp1252"))


def test_importacao_le_o_divisor_especial_da_trelicada(tmp_path):
    """VI.11z33 (D-2361): as duas últimas linhas do NERVURA.DAT dão o divisor da ponta da treliçada (vigota e faixa
    de borda); 1 e 150 → os dois critérios com 150."""
    from estructo.tqs.criterios_pasta import ler_criterios_modelo
    _nervura_dat(tmp_path, "1", "150.00")
    r = ler_criterios_modelo(tmp_path)
    assert r.valores["grelha_divisor_plastificacao_trelicada"] == (150.0, "NERVURA.DAT")
    assert r.valores["grelha_divisor_plastificacao_borda_trelicada"] == (150.0, "NERVURA.DAT")
    assert r.avisos == []


def test_divisor_padrao_da_trelicada_fica_o_do_estructo_com_aviso(tmp_path):
    """Chave 0 («Padrão»): o divisor que o TQS usa não foi medido; nada importado, um aviso."""
    from estructo.tqs.criterios_pasta import ler_criterios_modelo
    _nervura_dat(tmp_path, "0", "150.00")
    r = ler_criterios_modelo(tmp_path)
    assert "grelha_divisor_plastificacao_trelicada" not in r.valores
    assert "grelha_divisor_plastificacao_borda_trelicada" not in r.valores
    assert any("D-2361" in a for a in r.avisos)


def test_divisor_da_trelicada_fora_do_intervalo(tmp_path):
    from estructo.tqs.criterios_pasta import ler_criterios_modelo
    _nervura_dat(tmp_path, "1", "5000.00")
    r = ler_criterios_modelo(tmp_path)
    assert "grelha_divisor_plastificacao_trelicada" not in r.valores
    assert any("fora do intervalo" in a for a in r.avisos)
