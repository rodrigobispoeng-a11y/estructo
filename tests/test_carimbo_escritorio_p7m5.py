"""P.7m5: carimbo, revisões e observações no formato do escritório (pedidos do Eng. Rodrigo de 15/11/2026, 01h38 e
01h40 Cuiabá: «inclusive a folha e o carimbo», «deixe exatamente idêntico»; referências 004 (DXF) e 006 (PDF) em
privado/REF-PRANCHAS, que não entram no repositório).

Oráculo: as medidas do DXF 004 (cm de papel), passadas a mm e ao canto inferior esquerdo do carimbo:
- carimbo em x 65,6–83,1 e y 1,0–20,64 cm → 175 × 196,4 mm; no A1 (moldura 25…831 × 10…584) fica em
  (831 − 175, 10, 831, 10 + 196,4) = (656, 10, 831, 206,4);
- quadro externo 65,6–83,1 × 1,0–16,84 → (0, 0, 175, 158,4); faixa «PROJETO ESTRUTURAL» 65,8–80,2 × 4,4–5,29 →
  (2, 34, 146, 42,9), SOLID na camada 22; folha 80,4–82,9 × 1,2–5,29 → (148, 2, 173, 42,9), número a 0,8 cm (8 mm);
- revisões: cabeçalho 17,34–18,14 → y 163,4–171,4, linhas de 0,5 cm (5 mm) com 00 a 04 subindo até 20,64 → 196,4;
  colunas em 65,6 / 67,1 / 68,6 / 80,7 → x 0 / 15 / 30 / 151;
- observações 65,6–83,1 × 20,84–27,1 → 2 mm acima do carimbo, de 206,4 + 2 = 208,4 até 271,0 (na folha de armação).
"""
import pytest

from estructo.desenho import carimbo as cb
from estructo.desenho import folha as fl
from estructo.modelo.pranchas import CriteriosPranchas
from tests.test_carimbo_p7b import _projeto


def _elementos(conteudo="Armação de fundações", criterios=None):
    projeto, ed, _ = _projeto()
    f = next(x for x in ed.folhas if x.conteudo == conteudo)
    c = criterios or CriteriosPranchas()
    p = fl.papel_da_folha(f, c)
    return p, cb.desenhar(p, cb.dados_do_carimbo(projeto, ed, f, c), c), ed


def _linhas(elementos):
    return {tuple(sorted((tuple(round(v, 6) for v in a) for a in e.pontos))) for e in elementos if e.tipo == "linha"}


def test_posicao_e_quadros():
    p, el, _ = _elementos()
    assert p.carimbo == pytest.approx((656.0, 10.0, 831.0, 206.4))
    linhas = _linhas(el)
    assert ((656.0, 168.4), (831.0, 168.4)) in linhas                         # topo do quadro externo
    assert ((804.0, 12.0), (804.0, 52.9)) in linhas                           # lado esquerdo da folha
    (faixa,) = [e for e in el if e.tipo == "faixa"]
    assert faixa.pontos[0] == pytest.approx((658.0, 44.0)) and faixa.pontos[2] == pytest.approx((802.0, 52.9))
    textos = {e.texto: e for e in el if e.tipo == "texto"}
    assert {"PROJETO ESTRUTURAL", "FOLHA", "DATA", "ASSUNTO", "ARQ. ESTRUTURAL", "AUTOR DO PROJETO", "LOCAL:",
            "PROPRIETÁRIO:", "CPF/CNPJ:", "REV", "DES.", "DESCRIÇÃO", "OBSERVAÇÕES:"} <= set(textos)
    assert textos["002"].altura == pytest.approx(8.0)                         # a folha de armação é a 2.ª do edifício
    assert textos["FORMATO A1"].pontos[0] == pytest.approx((807.0, 14.2))


def test_revisoes_cabecalho_embaixo_e_linhas_subindo():
    _, el, _ = _elementos()
    linhas = _linhas(el)
    for y in (173.4, 181.4, 186.4, 191.4, 196.4, 201.4, 206.4):
        assert ((656.0, y), (831.0, y)) in linhas
    for x in (656.0, 671.0, 686.0, 807.0, 831.0):
        assert ((x, 173.4), (x, 206.4)) in linhas
    rotulos = {e.texto: e.pontos[0] for e in el if e.tipo == "texto" and e.campo == "revisoes"}
    assert {"00", "01", "02", "03", "04"} <= set(rotulos)
    assert rotulos["00"][1] == pytest.approx(182.9) and rotulos["04"][1] == pytest.approx(202.9)


def test_observacoes_so_na_armacao():
    p, el, _ = _elementos()
    assert p.reservas["notas"] == pytest.approx((656.0, 206.4, 831.0, 271.0))
    obs = [e for e in el if e.campo == "observacoes" and e.tipo == "texto"]
    assert obs[0].texto == "OBSERVAÇÕES:" and any("CA50 = 500MPa" in e.texto for e in obs)
    assert all(208.4 <= e.pontos[0][1] <= 271.0 for e in obs)
    p2, el2, _ = _elementos("Locação")
    assert not any(e.campo == "observacoes" for e in el2)
    assert p2.reservas["notas"][3] == pytest.approx(584.0)                     # fôrmas: as notas até o topo


def test_autores_local_e_escritorio():
    c = CriteriosPranchas(escritorio_nome="Escritório X", escritorio_endereco="Rua A, 1", escritorio_contato="Tel. 1",
                          desenhista="ROD")
    projeto, ed, _ = _projeto()
    projeto.obra.autores = ["Fulano de Tal (Eng. Civil CREA 123/MT)", "Beltrano | Eng. Civil CREA 456/MT"]
    projeto.obra.endereco = "Rua 02, QD 12"
    f = next(x for x in ed.folhas if x.conteudo == "Armação de fundações")
    f.revisoes = []
    f.revisao, f.data_emissao = 0, "15/11/2026"
    el = cb.desenhar(fl.papel_da_folha(f, c), cb.dados_do_carimbo(projeto, ed, f, c), c)
    textos = [e.texto for e in el if e.tipo == "texto"]
    assert {"FULANO DE TAL", "ENG. CIVIL CREA 123/MT", "BELTRANO", "ENG. CIVIL CREA 456/MT"} <= set(textos)
    assert {"ESCRITÓRIO X", "Rua A, 1", "Tel. 1", "ROD", "EMISSÃO INICIAL DA PRANCHA"} <= set(textos)
    assert "Rua 02, QD 12, Cuiabá/MT" in textos


def test_a4_reduz_o_carimbo_por_igual():
    """A4 deitado (297 × 210, moldura 25…287 × 10…200): altura útil 190 < 196,4 → fator 190/196,4."""
    k = 190.0 / 196.4
    p = fl.papel("A4", CriteriosPranchas())
    assert p.carimbo == pytest.approx((287.0 - 175.0 * k, 10.0, 287.0, 200.0))


def test_provisorio_continua_disponivel():
    p, el, _ = _elementos(criterios=CriteriosPranchas(modelo_carimbo="Provisório"))
    assert p.carimbo == (651.0, 10.0, 831.0, 130.0) and not any(e.tipo == "faixa" for e in el)
