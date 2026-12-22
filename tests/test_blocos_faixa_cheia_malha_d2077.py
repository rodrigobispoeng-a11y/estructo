"""D-2077 (OBRA-7, B10: 9 estacas ø60 em grade 3 × 3 a 1,50 m, bloco 390 × 390 × 150, pilar-parede 25 × 351): a
faixa sobre as estacas, de 1,2·φ = 72 cm (NBR 6118:2023, 22.7.4.1.1), não comportava 78,03 cm² nem em duas camadas
(com a gaiola ø12,5 e a ancoragem da obra). Aqui, com a gaiola mínima, a faixa de 100 cm²: ø25, ah = máx(2; 2,5;
1,2·1,9) = 2,5 cm → n·2,5 + (n − 1)·2,5 ≤ 72 → no máximo 14 barras por camada, contando as da gaiola que caem na
faixa; 100/4,909 = 21 barras → 11 por camada + as da gaiola > 14: não cabe.
O bloco vai para a malha uniforme do fundo (D-437), como o TQS (BLOCO.LST: 192,9 cm² necessários na largura toda):
207,9 cm² em ø25 → ⌈207,9/4,909⌉ = 43 barras (ø25 c/9, D-2071). Com faixas pequenas, segue a armação por faixas."""
import pytest

from estructo.fundacoes.blocos import armacao as ar
from estructo.fundacoes.blocos.contrato import Bloco, Estaca, PilarNoBloco, retangulo


def _b10():
    pos = [(x, y) for y in (-1.5, 0.0, 1.5) for x in (-1.5, 0.0, 1.5)]
    est = tuple(Estaca(f"E{k}", x, y, 0.60) for k, (x, y) in enumerate(pos, 1))
    return Bloco("B10", ((-1.95, -1.95), (1.95, -1.95), (1.95, 1.95), (-1.95, 1.95)), 1.50, est,
                 (PilarNoBloco("P10", 0.0, 0.0, retangulo(0.25, 3.51)),), embutimento=0.10, fck=40)


def _nec(as_faixa):
    faixas = tuple(ar.Faixa(d, p, as_faixa) for d in ("x", "y") for p in (-1.5, 0.0, 1.5))
    return ar.Necessidades(as_face=5.0, faixas=faixas, as_uniforme_x=207.9, as_uniforme_y=207.9)


def test_faixa_que_nao_comporta_vai_para_a_malha_uniforme():
    b = _b10()
    assert ar.em_grade(b)
    arm = ar.armar_bloco(b, _nec(100.0))
    malhas = [p for p in arm.pecas if p.familia in ("malha x", "malha y")]
    assert len(malhas) == 2 and not any(p.familia.startswith("faixa") for p in arm.pecas)
    for m in malhas:
        assert m.bitola == 25.0 and m.quantidade == 43
        assert m.quantidade * 4.909 >= 207.9
    assert any("D-2077" in a for a in arm.avisos)


def test_faixa_que_cabe_segue_por_faixas():
    arm = ar.armar_bloco(_b10(), _nec(10.0))
    assert any(p.familia.startswith("faixa") for p in arm.pecas)
    assert not any("D-2077" in a for a in arm.avisos)
