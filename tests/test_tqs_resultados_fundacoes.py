"""T.12d (27/11/2026): leitores de BLOCO.LST e PORLID.TXT do TQS e comparação por bloco com o Estructo.

Listagens sintéticas no formato das do TQS V22.13.2 (Mod-Padrão), sem o cabeçalho do licenciado.

Oráculos à mão:
- leitura: os números das linhas abaixo;
- Estructo, carga no bloco: soma de N dos pilares do bloco em cada combinação característica (as de ELU ficam de
  fora): C1 = 300 + 100 = 400 kN, C2 = 250 + 50 = 300 kN → máx 400, mín 300; maior reação de estaca nas
  características = 210 kN (a de 500 é de ELU);
- tolerância (TOLERANCIAS v1, item 5): |E − T| ≤ 0,005·9,80665 + 0,005·max_grupo + 0,01·|T|.
"""
from __future__ import annotations

from types import SimpleNamespace as NS

import pytest

from estructo.tqs import comparar_fundacoes as cf
from estructo.tqs import resultados_fundacoes as rf
from estructo.tqs.comparar_vigas import FORA, INFO, OK

G = 9.80665

BLOCO = """\
BLOCO:    1 - B1                                                Retang. (   1x)

.------------------------------------------------------------------------------.
|          TOTAL DE CARREGAMENTOS =   9  /  CARREGAMENTOS PRINCIPAIS:          |
.----------.---------.---------.---------.--------.--------.---------.---------.
|   Caso   | Nk[tf]  |Mxk[tf.m]|Myk[tf.m]| Fxk[tf]| Fyk[tf]|Mx*[tf.m]|My*[tf.m]|
.----------.---------.---------.---------.--------.--------.---------.---------.
|   6(Dim )|    41.71|    -0.35|     0.01|   0.018|   0.022|    -0.36|     0.02|
|   7(Rmin)|    30.30|     0.45|    -0.01|  -0.025|   0.050|     0.43|    -0.02|
.--------------------------.-------------.------------------.------------------.
| Estacas=  2  fi  =  25.0 | FN=    41.7 | TensLimP=  136.6 | zmin   =   25.0  |
| DisX=  75.0              | MX=    -0.4 | TensPil =   96.9 | zmax   =   35.5  |
| Xbl = 135.0  Ybl =  60.0 | MY=     0.0 |                  | z      =   40.5  |
| Alt =  50.0  Vol = 0.405 |-------------| TensLimE=  115.7 | AnguloX=   58.3  |
| Xpil=  50.0  Ypil=  20.0 | FEq=   42.8 | TensEst =   75.1 |                  |
| Área de forma:      1.95 | Fmx=   21.4 |                  |                  |
| Altb=   5.0  DisF=  30.0 | Fmn=   15.6 |                  | y      =    0.0  |
.------------------------------------------------------------------------------.
| Prin.X:    5.1 =   5 {12.5 C/  12.5(d) Susp.Y:    2.0 =   7 { 6.3 C/  20.0(d)|
| P.Estr:    0.9 =   3 { 6.3 C/  20.0(d) Laterl:    1.0 =   4 { 6.3 C/  12.5(d)|
.------------------------------------------------------------------------------.
|                                    AVISOS                                    |
.------------------------------------------------------------------------------.
| AVISO: Bloco com altura útil   40.50 cm maior do que a alt. máxima  35.50 cm.|
| AVISO: Ângulo da biela de compressão ( 58.3 graus) maior do que 55 graus.    |
.------------------------------------------------------------------------------.
"""

_GR = ("FX MAX", "FY MAX", "FZ MAX", "MX MAX", "MY MAX", "MZ MAX", "FX MIN", "FY MIN", "FZ MIN")


def _porlid():
    cab = " Elem\t" + "".join(f"{g}-ELU2-Verificações\t-\t-\t-\t-\t-\t" for g in _GR)
    sub = " \t" + "\t".join(["Fz", "Fx", "Fy", "Mx", "My", "Mz"] * len(_GR))
    vals = []
    for g in _GR:
        fz = {"FZ MAX": "41,71", "FZ MIN": "30,30"}.get(g, "35,00")
        vals += [f"   {fz}", "    0,02", "    0,02", "   -0,35", "    0,01", "   -0,00"]
    return "\n".join([cab, sub, " B1\t" + "\t".join(vals)]) + "\n"


def test_le_bloco_lst():
    b = rf.ler_bloco_lst(BLOCO)["B1"]
    assert (b.numero, b.tipo, b.estacas, b.phi_estaca_cm) == (1, "Retang", 2, 25.0)
    assert (b.xbl_cm, b.ybl_cm, b.altura_cm) == (135.0, 60.0, 50.0)
    assert (b.fn_tf, b.feq_tf, b.fmx_tf, b.fmn_tf) == (41.7, 42.8, 21.4, 15.6)
    assert [(c.caso, c.papel, c.nk_tf, c.mxk_tfm, c.myk_tfm) for c in b.casos] == [
        (6, "Dim", 41.71, -0.35, 0.01), (7, "Rmin", 30.30, 0.45, -0.01)]
    prin = b.armaduras[0]
    assert (prin.nome, prin.as_cm2, prin.n, prin.bitola_mm, prin.s_cm, prin.distribuicao) == (
        "Prin.X", 5.1, 5, 12.5, 12.5, "d")
    assert prin.texto == "5 ø12,5 c/12,5"
    assert [a.nome for a in b.armaduras] == ["Prin.X", "Susp.Y", "P.Estr", "Laterl"]
    assert len(b.avisos) == 2 and "58.3 graus" in b.avisos[1]


def test_le_porlid_pelo_cabecalho():
    c = rf.ler_porlid(_porlid())["B1"]
    assert (c.fz_max, c.fz_min) == (41.71, 30.30)
    assert c.concomitantes_max == (41.71, 0.02, 0.02, -0.35, 0.01, -0.0)


def _proc():
    def comb(nome, fin, ns):
        return NS(nome=nome, finalidade=fin, carregamento=NS(esforcos={f"P{i}": NS(N=n) for i, n in enumerate(ns)}))
    combs = [comb("C1", "característica", (300.0, 100.0)), comb("C2", "característica", (250.0, 50.0)),
             comb("ELU1", "ELU", (420.0, 140.0))]
    reac = {"C1": NS(estacas=(NS(normal=210.0), NS(normal=190.0))), "C2": NS(estacas=(NS(normal=150.0),)),
            "ELU1": NS(estacas=(NS(normal=500.0),))}
    bloco = NS(contorno=((0, 0), (1.35, 0), (1.35, 0.60), (0, 0.60)), altura=0.50,
               estacas=(NS(diametro=0.25), NS(diametro=0.25)))
    arm = NS(pecas=(NS(familia="inferior x", quantidade=5, grupos=1, bitola=12.5),
                    NS(familia="pele", quantidade=4, grupos=1, bitola=6.3)))
    b = NS(nome="B1", resultado=NS(bloco=bloco, envoltoria=NS(por_combinacao=reac)), combinacoes=combs,
           armacao=arm, ok=True, erro=None)
    return NS(blocos={"b1": b})


def test_blocos_do_estructo():
    e = cf.blocos_do_estructo(_proc())["B1"]
    assert (e.estacas, e.phi_estaca_cm, e.altura_cm) == (2, 25.0, 50.0)
    assert e.dim_cm == pytest.approx((60.0, 135.0))
    assert (e.nk_max, e.nk_min, e.r_estaca_max) == (400.0, 300.0, 210.0)
    assert e.armadura == "inferior x: 5 ø12,5" and e.situacao == "atende"


def test_comparacao_do_bloco_e_tolerancia():
    blocos, cargas = rf.ler_bloco_lst(BLOCO), rf.ler_porlid(_porlid())
    t_max, t_min = 41.71 * G, 30.30 * G
    mg = t_max
    lim = 0.005 * G + 0.005 * mg + 0.01 * t_max            # 0,049 + 2,045 + 4,090 = 6,185 kN
    est = {"B1": cf.BlocoEstructo("B1", 2, 25.0, (60.0, 135.0), 50.0, t_max + 0.9 * lim, t_min + 20.0, 220.0,
                                  "inferior x: 5 ø12,5", "atende")}
    comps, avisos = cf.comparar_edificio(blocos, cargas, est)
    (b1,) = comps
    lin = {x.grandeza: x for x in b1.linhas}
    assert lin["Estacas"].situacao == OK and lin["Diâmetro da estaca"].situacao == OK
    assert lin["Planta: menor dimensão"].situacao == OK and lin["Altura"].situacao == OK
    assert lin["Nk máx no bloco"].situacao == OK and lin["Nk mín no bloco"].situacao == FORA
    assert lin["Nk máx no bloco"].tqs == pytest.approx(t_max)
    assert lin["Estaca mais solicitada (TQS: FEq/n)"].situacao == INFO
    assert lin["Estaca mais solicitada (TQS: FEq/n)"].tqs == pytest.approx(21.4 * G)
    assert lin["Principal"].texto_tqs == "Prin.X 5 ø12,5 c/12,5"
    assert lin["Principal"].texto_estructo == "inferior x: 5 ø12,5"
    assert sum("(TQS): AVISO" in a for a in b1.avisos) == 2 and not avisos
    comps, avisos = cf.comparar_edificio(blocos, cargas, {"B9": est["B1"]})
    assert any("sem par" in a for a in comps[0].avisos) and avisos == ["Blocos só no Estructo: B9"]


def test_ler_fundacoes_da_pasta(tmp_path):
    (tmp_path / "FUNDAC").mkdir()
    (tmp_path / "FUNDAC" / "BLOCO.LST").write_bytes(BLOCO.encode("cp1252"))
    assert cf.tem_resultados_de_fundacoes(tmp_path)
    blocos, cargas, avisos = cf.ler_fundacoes(tmp_path)
    assert set(blocos) == {"B1"} and cargas == {} and avisos == ["ESPACIAL\\PORLID.TXT não encontrado na pasta do TQS"]
    with pytest.raises(ValueError):
        cf.ler_fundacoes(tmp_path / "FUNDAC")


def test_janela_fundacoes(qtbot, tmp_path):
    from estructo_ui.janelas.comparar_tqs import JanelaCompararTQS
    (tmp_path / "FUNDAC").mkdir()
    (tmp_path / "FUNDAC" / "BLOCO.LST").write_bytes(BLOCO.encode("cp1252"))

    def comparar_fundacoes(pasta):
        return cf.comparar_edificio(rf.ler_bloco_lst(BLOCO), rf.ler_porlid(_porlid()), cf.blocos_do_estructo(_proc()))

    janela = JanelaCompararTQS(lambda *a: ([], []), [("p1", "Tipo")], str(tmp_path), "p1",
                               comparar_pilares=lambda p: ([], []), comparar_fundacoes=comparar_fundacoes)
    qtbot.addWidget(janela)
    janela.elemento.setCurrentText("Fundações")
    assert janela.fundacoes and janela.botao.isEnabled() and not janela.planta.isVisibleTo(janela)
    assert janela.executar() and janela.lista.count() == 1
    assert janela.tabela.rowCount() == len(janela.comparacoes[0].linhas)
    saida = tmp_path / "f.csv"
    janela.gravar_csv(str(saida))
    assert saida.read_text(encoding="utf-8-sig").splitlines()[1].startswith("Fundações;B1;;")


def test_comando_compara_fundacoes_pede_processamento(qtbot, tmp_path):
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.definir_projeto(Projeto(obra=Obra("x"), edificios=[Edificio("x", pavimentos=[
        Pavimento("Tipo", 3.0, 3.0, "Tipo")])]))
    abertas = []
    janela.comandos_modelador.janela_comparar_tqs = lambda *a: abertas.append(a)
    assert janela.comandos_modelador.comparar_tqs()
    with pytest.raises(ValueError, match="não foram processadas"):
        abertas[0][5](str(tmp_path))
