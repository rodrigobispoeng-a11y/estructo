"""Q.4b: leitor dos esforços de fundação do TQS. Oráculo: conversão à mão (1 tf = 9,80665 kN) de um arquivo sintético
no formato da exportação (nenhum arquivo do TQS no repositório). A convenção de sinais (identidade, Mx pela mão direita)
foi conferida no FundaCalc contra a planilha de verificação do bloco B21; o sinal de Mz segue a mão direita (D-215, conferido no TQS)."""
import pytest

from estructo.fundacoes.blocos import cargas as cg
from estructo.tqs import esforcos_fundacao as ef

TEXTO = ("Bloco\tTodas permanentes e acidentais dos pavimentos\t-\t-\t-\t-\t-\tVento (1) 90°\t-\t-\t-\t-\t-"
         "\tVento (2) 270°\t-\t-\t-\t-\t-\n"
         "\tFz\tFx\tFy\tMx\tMy\tMz\tFz\tFx\tFy\tMx\tMy\tMz\tFz\tFx\tFy\tMx\tMy\tMz\n"
         "B1\t100,0\t1,0\t-2,0\t3,0\t-4,0\t0,5\t5\t0\t2\t-6\t0\t0\t-5\t0\t-2\t6\t0\t0\n"
         "TOTAL\t100\t0\t0\t0\t0\t0\t0\t0\t0\t0\t0\t0\t0\t0\t0\t0\t0\t0\n"
         "B2+BE54\t60\t0\t0\t0\t0\t0\t1\t1\t1\t1\t1\t1\t2\t2\t2\t2\t2\t2\n")


def test_leitura_e_conversao():
    blocos, avisos = ef.ler_texto(TEXTO)
    assert list(blocos) == ["B1", "B2+BE54"]                       # a linha TOTAL não é bloco
    assert avisos == []
    c1, v90, v270 = blocos["B1"]
    assert (c1.nome, c1.tipo) == ("Caso 1", cg.MISTO)
    assert (v90.nome, v90.tipo) == ("Vento 90°", cg.VENTO) and v270.nome == "Vento 270°"
    e = c1.esforcos["B1"]
    g = 9.80665
    assert (e.N, e.Vx, e.Vy, e.Mx, e.My, e.T) == pytest.approx((100 * g, 1 * g, -2 * g, 3 * g, -4 * g, 0.5 * g))
    assert v90.esforcos["B1"].Mx == pytest.approx(-6 * g)
    assert (c1.direcao, v90.direcao, v270.direcao) == (None, 90.0, 270.0)   # pareia vento e desaprumo (11.3.3.4.1)


def test_convencao_e_combinacao_com_o_motor():
    blocos, _ = ef.ler_texto(TEXTO, ef.Convencao(t=-1.0))
    assert blocos["B1"][0].esforcos["B1"].T == pytest.approx(-0.5 * 9.80665)
    combs, avisos = cg.gerar(blocos["B1"], finalidades=(cg.CARACTERISTICA,), com_peso_proprio=False)
    # Caso 1, Caso 1 + V90, Caso 1 + V270 (soma direta do FundaCalc como caso particular, D-205)
    assert [{p.caso: p.fator for p in c.parcelas} for c in combs] == [
        {"Caso 1": 1.0}, {"Caso 1": 1.0, "Vento 90°": 1.0}, {"Caso 1": 1.0, "Vento 270°": 1.0}]
    assert combs[1].carregamento.esforcos["B1"].N == pytest.approx(105 * 9.80665)


def test_sem_mz_titulo_desconhecido_e_erros():
    t = ("Bloco\tEmpuxo\t-\t-\t-\t-\n\tFz\tFx\tFy\tMx\tMy\nB1\t1\t2\t3\t4\t5\n")
    blocos, avisos = ef.ler_texto(t)
    assert blocos["B1"][0].tipo == cg.VARIAVEL and len(avisos) == 2
    with pytest.raises(ValueError, match="faltam"):
        ef.ler_texto("Bloco\tCaso\t-\n\tFz\tFx\nB1\t1\t2\n")
    with pytest.raises(ValueError, match="repetido"):
        ef.ler_texto(t + "B1\t1\t2\t3\t4\t5\n")
    with pytest.raises(ValueError, match="incompleta"):
        ef.ler_texto("Bloco\tCaso\t-\t-\t-\t-\n\tFz\tFx\tFy\tMx\tMy\nB1\t1\t2\n")
    assert ef.ler_arquivo(t.encode("cp1252"))[0]["B1"][0].esforcos["B1"].My == pytest.approx(5 * 9.80665)


def test_desaprumo_herda_a_direcao_do_vento_de_mesmo_numero():
    """D-215 (CT-D1-0): Desaprumo n tem a direção do Vento n (0° = +X). Sem vento de mesmo número, fica sem ângulo."""
    texto = ("Bloco\tVento (1) 90°\t-\t-\t-\t-\tVento (3) 0°\t-\t-\t-\t-\tDesaprumo (1)\t-\t-\t-\t-"
             "\tDesaprumo (3)\t-\t-\t-\t-\tDesaprumo (5)\t-\t-\t-\t-\n"
             + "\tFz\tFx\tFy\tMx\tMy" * 5 + "\n"
             + "B1" + "\t0\t0\t1\t0\t0" * 5 + "\n")
    blocos, _ = ef.ler_texto(texto)
    nomes = [(c.nome, c.tipo, c.direcao) for c in blocos["B1"]]
    assert nomes == [("Vento 90°", cg.VENTO, 90.0), ("Vento 0°", cg.VENTO, 0.0),
                     ("Desaprumo 90°", cg.DESAPRUMO, 90.0), ("Desaprumo 0°", cg.DESAPRUMO, 0.0),
                     ("Desaprumo (5)", cg.DESAPRUMO, None)]
