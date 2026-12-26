"""T.12a (26/11/2026): leitura dos resultados de vigas do TQS (VGESFS, RELGER) e comparação com o Estructo.

Listagens SINTÉTICAS no layout das do TQS (nada do TQS entra no repositório, CLAUDE.md). Oráculo independente: viga
biapoiada com carga uniforme, cálculo manual documentado aqui:
    q = 10 kN/m (ELU ÷ 1,4), L = 4,00 m entre eixos;
    M(x) = q·x·(L − x)/2 → M(L/2) = q·L²/8 = 20,0 kN·m; V(x) = q·(L/2 − x) → V(0) = 20,0 kN; R = q·L/2 = 20,0 kN.
No TQS (tf): 20,0 / 9,80665 = 2,039 tf·m e 2,039 tf. ELU do Estructo = 1,4 × esses valores (o comparador divide
por γf = 1,4).
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from estructo.tqs import comparar_vigas as cv
from estructo.tqs import resultados_vigas as rv
from estructo.unidades import KN_POR_TF
from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import ELU, SOLVER, DiagramaViga, Envoltoria, EsforcoViga

Q, L = 10.0, 4.0


def _m(x):
    return Q * x * (L - x) / 2


def _v(x):
    return Q * (L / 2 - x)


def _serie(f, fator=1.0):
    return "  ".join(f"{f(L * i / 12) / KN_POR_TF * fator:8.3f}" for i in range(13))


def _vgesfs(fator=1.0, nomes=("P1", "P2")):
    r = Q * L / 2 / KN_POR_TF * fator
    return f"""CLIENTE FICTICIO                    V G E S F S   - Calculo de Esforcos Solicitantes em Vigas  (V12  )
RUA FICTICIA, 1
  T  Q  S                Projeto:        1   - Tipo
CAD / Vigas                 VIGA:        1   - V1
------------------------------------------------------------------------------
   VAO    COMPRIM.  LARGURA    ALTURA  B COLAB.S.B COLAB.I.TIPO SECAO
    1       4.000     0.140     0.400     0.000     0.000     1.000

                            ESFORCOS PROVENIENTES DE GRELHA/PORTICO ESPACIAL
Q MN. VAO= 1  {_serie(_v, fator)}

M MN. VAO= 1  {_serie(lambda x: 0.0)}

Q MX. VAO= 1  {_serie(_v, fator)}

M MX. VAO= 1  {_serie(_m, fator)}

R.APOIO-NO. MAXIMOS MINIMOS LARGURA   DEPEV MORTE   NOME   M.I.MX M.I.MN
         1    {r:5.3f}   {r:5.3f}    0.20    0.00    0. {nomes[0]}         0.00   0.00
         2    {r:5.3f}   {r:5.3f}    0.20    0.00    0. {nomes[1]}         0.00   0.00
"""


RELGER = """CLIENTE FICTICIO                      R E L G E R   -  Relatorio geral de vigas         (V22.13.2   )     Pg   1
                         fck=250.kgF/cm2  Aco :CA 50                            -  Esforcos Caracteristicos
Viga=    1  V1                             Eng.E=Nao /Eng.D=Nao /Repet= 3 /NAnd= 3 /Red V Ext=Nao /Fat.Alt=1.00 /Cob/S=2.5 0.0 CM

-------------------------------   G  E  O  M  E  T  R  I  A       E      C  A  R  G  A  S    ---
Vao= 1  /L=  4.00 /B= 0.14 /H=  0.40  /BCs= 0.00 /BCi= 0.00 /TpS=  1 /Esp.LS= 0.00 /Esp.LI= 0.00 FSp.Ex= 0.20   [M]
--Solicitações provenientes de modelo de grelha e/ou pórtico espacial---  Estrut. Nós FIXOS --- DeltaE=1.00   DeltaD=0.90  ---

FLEXAO-| E S Q U E R D A                         | M E I O   D O    V A O                     | D I R E I T A
       | M.[-] =      0.0 tf* m                  | M.[+] Max=      2.0 tf* m - Abcis.= 200    | M.[-] =      0.0  tf* m
[tf,cm]| As =   0.84  -SRAS-   [  2 B 10.0mm]    | AsL=   0.00   ------                       | As =   0.84  -SRAS- [  2 B 10.0mm]
       | AsL=   0.00  ------       x/d  =0.02    | As =   2.10   -SRAS-  [  3 B 10.0mm ]      | AsL=   0.00  ------     x/d  =0.02
       |                           x/dMx=0.45    | Arm.Lat.=[2 X -- B --- mm] - LN=  0.7      |                         x/dMx=0.45

CISALHAMENTO-  Xi    Xf    Vsd   VRd2 MdC Ang. Asw[C] Aswmin Asw[C+T]  Bit  Esp NR AsTrt AsSus            M E N S A G E M
[tf,cm]        0.- 200.   2.85  21.50   1  45.    0.0    1.4      1.4  5.0 18.0  2   0.0   0.0
             200.- 400.   2.85  21.50   1  45.    0.0    1.4      1.4  5.0 18.0  2   0.0   0.0

REAC. APOIO - No.   Maximos   Minimos   Largura    DEPEV  Morte    Nome     M.I.Mx M.I.Mn          Pilares:
               1     2.039     2.039      0.20     0.00      0   P1         0.00   0.00      1      0
==================================================================================================================================
"""


def test_ler_vgesfs_series_e_reacoes():
    vigas, avisos = rv.ler_vgesfs(_vgesfs().encode("latin-1"))
    assert avisos == [] and list(vigas) == ["V1"]
    v = vigas["V1"].vaos[0]
    assert (v.numero, v.comprimento, v.b, v.h) == (1, 4.0, 0.14, 0.4)
    assert len(v.m_max) == 13 and v.m_max[6] == pytest.approx(20.0 / KN_POR_TF, abs=5e-4)
    assert v.q_max[0] == pytest.approx(20.0 / KN_POR_TF, abs=5e-4)
    assert v.abscissas[6] == pytest.approx(2.0)
    r = vigas["V1"].reacoes
    assert [x.nome for x in r] == ["P1", "P2"] and r[0].maxima == pytest.approx(2.039, abs=5e-4)


def test_ler_vgesfs_sem_vigas_e_erro():
    with pytest.raises(ValueError):
        rv.ler_vgesfs(b"listagem qualquer\n")


def test_ler_relger_hipoteses_flexao_cisalhamento():
    r = rv.ler_relger(RELGER)
    assert (r.versao, r.fck_kgf_cm2, r.aco, r.estado) == ("V22.13.2", 250.0, "CA-50", "característicos")
    v = r.vigas["V1"]
    assert (v.repeticoes, v.cobrimento, v.fator_alternancia) == (3, 2.5, 1.0)
    vao = v.vaos[0]
    assert (vao.nos, vao.delta_e, vao.delta_d) == ("fixos", 1.0, 0.9)
    assert vao.vao.as_ == 2.10 and vao.vao.regime == "SRAS" and vao.vao.barras == "3 B 10.0mm"
    assert vao.vao.abscissa == 200.0 and vao.vao.m == 2.0
    assert vao.esquerda.as_ == 0.84 and vao.esquerda.x_d == 0.02 and vao.esquerda.m == 0.0
    assert len(vao.cisalhamento) == 2
    t = vao.cisalhamento[0]
    assert (t.xi, t.xf, t.vsd, t.modelo, t.angulo, t.asw_min, t.bitola, t.espacamento, t.ramos) == \
        (0.0, 200.0, 2.85, "I", 45.0, 1.4, 5.0, 18.0, 2)


def test_tolerancia_v1_formula():
    # |E − T| ≤ atol + rtol·|T|; item 8: rtol 2 %, piso 1 % de max_grupo. T = 100, max_grupo = 100: limite 3,0
    assert cv.avaliar(102.9, 100.0, cv.TOL_ESFORCO, 100.0) == cv.OK
    assert cv.avaliar(103.1, 100.0, cv.TOL_ESFORCO, 100.0) == cv.FORA
    # item 13: piso mínimo de 0,05 cm²: T = 0,10, E = 0,16 → limite 0,05 + 0,003 = 0,053 → fora
    assert cv.avaliar(0.16, 0.10, cv.TOL_AS, 0.0) == cv.FORA
    assert cv.avaliar(0.15, 0.10, cv.TOL_AS, 0.0) == cv.OK


def _viga_estructo(invertida=False, fator=1.0):
    """Viga do Estructo com o eixo do centro de P1 (s = 0,1) ao de P2 (s = 4,1); ELU = 1,4 × o oráculo."""
    a1, a2 = ApoioViga("P1", "PILAR", 0.0, 0.2), ApoioViga("P2", "PILAR", 4.0, 4.2)
    if invertida:
        a1, a2 = ApoioViga("P2", "PILAR", 0.0, 0.2), ApoioViga("P1", "PILAR", 4.0, 4.2)
    ent = VigaEntrada("v1", "V1", 0.14, 0.40, 4.2, (a1, a2), (VaoViga(1, 0.2, 4.0, a1, a2),))
    xs = tuple(0.1 + L * i / 48 for i in range(49))
    g = 1.4 * fator
    m = tuple(g * _m(x - 0.1) for x in xs)
    v = tuple(g * _v(x - 0.1) for x in xs)          # simétrica: V(s) = dM/ds igual nos dois sentidos
    esf = EsforcoViga("v1", SOLVER, (DiagramaViga("ELU1", ELU, xs, m, v),))
    env = Envoltoria(xs, m, tuple(0.0 for _ in xs), v, v, tuple(0.0 for _ in xs))
    flex = [SimpleNamespace(rotulo="Vão 1", resultado=SimpleNamespace(as_adotada=2.10 * fator, x_d=0.10))]
    est = SimpleNamespace(phi=5.0, s=18.0, ramos=2, por_ramo=0.0)
    cort = [SimpleNamespace(vao=1, vsd=2.85 * KN_POR_TF * fator,
                            cortante=SimpleNamespace(asw_calc=0.014, asw_min=0.014), estribos=est)]
    res = SimpleNamespace(envoltoria=env, flexao=flex, cortante=cort, parametros=dm.ParametrosViga(fck=25.0))
    return SimpleNamespace(nome="V1", entrada=ent, esforco=esf, dimensionamento=res, erro=None)


def test_comparar_viga_biapoiada_dentro_da_tolerancia():
    vigas, _ = rv.ler_vgesfs(_vgesfs())
    c = cv.comparar_viga(vigas["V1"], _viga_estructo(), rv.ler_relger(RELGER))
    por = {x.grandeza: x for x in c.linhas}
    assert por["Mk+ máx"].tqs == pytest.approx(20.0, abs=0.01) and por["Mk+ máx"].estructo == pytest.approx(20.0)
    assert por["Mk+ máx"].situacao == cv.OK
    assert por["Vk esq."].situacao == cv.OK and por["Vk dir."].situacao == cv.OK
    assert por["R máx P1"].estructo == pytest.approx(20.0) and por["R máx P1"].situacao == cv.OK
    assert por["As vão (+)"].situacao == cv.OK and por["Vsd máx"].situacao == cv.OK
    assert c.fora == 0 and not c.invertida
    h = {x.item: x for x in c.hipoteses}
    assert h["Nós da estrutura"].tqs == "fixos" and h["Redistribuição δ"].tqs == "1 / 0,9" and h["Concreto"].iguais


def test_comparar_viga_diferenca_de_5_por_cento_fica_fora():
    vigas, _ = rv.ler_vgesfs(_vgesfs())
    c = cv.comparar_viga(vigas["V1"], _viga_estructo(fator=1.05), rv.ler_relger(RELGER))
    por = {x.grandeza: x for x in c.linhas}
    assert por["Mk+ máx"].situacao == cv.FORA and por["Mk+ máx"].diferenca_pct == pytest.approx(5.0, abs=0.1)
    assert por["R máx P1"].situacao == cv.FORA


def test_comparar_viga_sentido_invertido():
    vigas, _ = rv.ler_vgesfs(_vgesfs())
    c = cv.comparar_viga(vigas["V1"], _viga_estructo(invertida=True), rv.ler_relger(RELGER))
    assert c.invertida
    por = {x.grandeza: x for x in c.linhas}
    assert por["Mk+ máx"].situacao == cv.OK and por["R máx P2"].situacao == cv.OK


def test_comparar_pavimento_casa_pelo_numero_do_ldf():
    vigas, _ = rv.ler_vgesfs(_vgesfs().replace("- V1", "- VE1"))
    proc = SimpleNamespace(vigas={"v1": _viga_estructo()})
    comps, avisos = cv.comparar_pavimento(vigas, proc, None)
    assert comps[0].nome == "VE1" and comps[0].linhas
    assert any("mesmo número no LDF" in a for a in avisos)
    assert cv.linhas_csv(comps, "Tipo")[0][0] == "Planta" and len(cv.linhas_csv(comps)) == len(comps[0].linhas) + 1


def test_ler_planta_da_pasta(tmp_path):
    (tmp_path / "Tipo" / "VIGAS").mkdir(parents=True)
    (tmp_path / "Tipo" / "VIGAS" / "VGESFS.LST").write_text(_vgesfs(), encoding="latin-1")
    (tmp_path / "Tipo" / "VIGAS" / "RELGER.LST").write_text(RELGER, encoding="latin-1")
    (tmp_path / "Cobertura").mkdir()
    assert cv.plantas_com_resultados(tmp_path) == ["Tipo"]
    esf, relger, avisos = cv.ler_planta(tmp_path, "Tipo")
    assert "V1" in esf and relger is not None and avisos == []
    with pytest.raises(ValueError):
        cv.ler_planta(tmp_path, "Cobertura")


def test_janela_comparar_resultados(qtbot, tmp_path):
    from estructo_ui.janelas.comparar_tqs import JanelaCompararTQS
    (tmp_path / "Tipo" / "VIGAS").mkdir(parents=True)
    (tmp_path / "Tipo" / "VIGAS" / "VGESFS.LST").write_text(_vgesfs(), encoding="latin-1")
    pedidos = []

    def comparar(pasta, planta, pav):
        pedidos.append((pasta, planta, pav))
        vigas, _ = rv.ler_vgesfs(_vgesfs())
        return [cv.comparar_viga(vigas["V1"], _viga_estructo(fator=1.05), rv.ler_relger(RELGER))], []

    janela = JanelaCompararTQS(comparar, [("p0", "Fundação"), ("p1", "Tipo")], str(tmp_path), "p1")
    qtbot.addWidget(janela)
    assert janela.planta.currentText() == "Tipo"
    assert janela.executar() and pedidos == [(str(tmp_path), "Tipo", "p1")]
    assert janela.lista.count() == 1 and "fora" in janela.lista.item(0).text()
    assert janela.tabela.rowCount() == len(janela.comparacoes[0].linhas)
    janela.so_fora.setChecked(True)
    assert 0 < janela.tabela.rowCount() < len(janela.comparacoes[0].linhas)
    assert janela.hipoteses.rowCount() == len(janela.comparacoes[0].hipoteses)
    saida = tmp_path / "c.csv"
    janela.gravar_csv(str(saida))
    assert saida.read_text(encoding="utf-8-sig").splitlines()[0].startswith("Planta;Viga;Vão")
    janela.avisos = ["aviso da planta"]
    janela._mostrar_viga(0)
    assert "aviso da planta" in janela.resumo.text()
    janela.grafico.resize(800, 400)
    janela.grafico.grab()                                  # desenha sem erro


def test_comando_comparar_resultados(qtbot, tmp_path):
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    assert janela.registro.implementado("bim.comparar_tqs")
    assert not janela.comandos_modelador.comparar_tqs()              # sem projeto: só o aviso
    e = Edificio("x", pavimentos=[Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    janela.definir_projeto(Projeto(obra=Obra("x"), edificios=[e]))
    abertas = []
    janela.comandos_modelador.janela_comparar_tqs = lambda comparar, pavs, pasta, atual, *_: abertas.append(
        (comparar, pavs))
    assert janela.comandos_modelador.comparar_tqs()
    comparar, pavs = abertas[0]
    assert [n for _i, n in pavs] == ["Tipo"]
    with pytest.raises(ValueError, match="não foi processado"):
        comparar(str(tmp_path), "Tipo", pavs[0][0])                   # sem processamento global: pede para rodar


# --- T.12b (27/11/2026): TEV, origem e combinações da envoltória do TQS -------------------------------------------
def _linhas_tev(chave, f, fator=1.0):
    """Série de 13 valores em duas linhas, a 1ª terminando em « -» (layout do TEV)."""
    v = [f"{f(L * i / 12) / KN_POR_TF * fator:9.3f}" for i in range(13)]
    return f"      {chave}{''.join(v[:7])} -\n         {''.join(v[7:])}\n"


def _tev(portico=True, vento=True):
    carreg = ["$        9  ELU1/PERMACID/PP+PERM+ACID"]
    if vento:
        carreg += ["$       10  ELU1/ACIDCOMB/PP+PERM+ACID+0.6VENT1",
                   "$       11  ELU1/ACIDCOMB/PP+PERM+0.8ACID+VENT1"]
    r = Q * L / 2 / KN_POR_TF
    return ("$-----------------------------------------------------------------------------\n"
            "$   TQS Formas - Transferência de esforços de pórtico espacial para vigas\n"
            "$   CLIENTE FICTICIO\n"
            "$   CARREG  OBS\n" + "\n".join(carreg) + "\n$\n"
            + ("$   Carregamentos multiplicados por GAMAZ:\n$   Caso     GAMAZ\n$     10     1.205\n"
               "$     11     1.212\n" if vento else "")
            + "$-----------------------------------------------------------------------------\n"
            + ("DEFINE CVPORTICO\n" if portico else "")
            + "\nSELECIONE TODAS\n\nDEFINE NPDIAG 13\n\nV1\n"
            + f"   RMX     {r:8.3f} {r:8.3f}\n   RMN     {r:8.3f} {r:8.3f}\n   VAO  2\n"
            + _linhas_tev("MMX", _m) + _linhas_tev("CMX", _v) + _linhas_tev("NMX", lambda x: 1.0)
            + _linhas_tev("MMN", lambda x: 0.0) + _linhas_tev("CMN", _v) + _linhas_tev("NMN", lambda x: -2.0)
            + "$    ATENÇÃO: aviso qualquer\n")


def test_ler_tev_portico_com_vento():
    t = rv.ler_tev(_tev().encode("latin-1"))
    assert t.portico and t.origem == "pórtico espacial"
    assert [c.numero for c in t.carregamentos] == [9, 10, 11]
    assert t.tem_horizontal and not t.so_verticais
    assert t.gamaz == {10: 1.205, 11: 1.212}
    v = t.vigas["V1"]
    assert v.vaos[0].numero == 2 and len(v.rmx) == 2
    assert v.vaos[0].series["MMX"][6] == pytest.approx(20.0 / KN_POR_TF, abs=5e-4)   # q·L²/8 = 20 kN·m
    assert len(v.vaos[0].series["NMN"]) == 13 and t.avisos == []
    # o vão 2 do TEV casa com o vão 1 da VGESFS pelos valores, não pelo número
    vg, _ = rv.ler_vgesfs(_vgesfs())
    assert rv.vao_tev_correspondente(v, vg["V1"].vao(1)) is v.vaos[0]
    assert rv.vao_tev_correspondente(v, rv.ler_vgesfs(_vgesfs(fator=1.05))[0]["V1"].vao(1)) is None


def test_ler_tev_grelha_so_verticais():
    t = rv.ler_tev(_tev(portico=False, vento=False))
    assert t.origem == "grelha" and t.so_verticais and not t.gamaz


def test_comparacao_mostra_origem_e_vento_do_tqs():
    vigas, _ = rv.ler_vgesfs(_vgesfs())
    proc = SimpleNamespace(vigas={"v1": _viga_estructo()})
    comps, avisos = cv.comparar_pavimento(vigas, proc, None, tev=rv.ler_tev(_tev()))
    hip = {h.item: h for h in comps[0].hipoteses}
    assert "pórtico espacial" in hip["Modelo dos esforços"].tqs and hip["Modelo dos esforços"].igual is False
    assert "VENT1" in hip["Ações na envoltória"].tqs and hip["Ações na envoltória"].igual is False
    assert "GAMAZ 1,205–1,212" in hip["Ações na envoltória"].tqs
    assert any("inclui vento" in a for a in avisos)
    n = next(x for x in comps[0].linhas if x.grandeza.startswith("Nk"))
    assert n.situacao == cv.INFO and n.texto_tqs == "1,00 / -2,00"        # N do fixture: +1 kN e −2 kN
    # TEV de grelha, só verticais: hipóteses iguais, sem o aviso do vento
    comps, avisos = cv.comparar_pavimento(vigas, proc, None, tev=rv.ler_tev(_tev(portico=False, vento=False)))
    hip = {h.item: h for h in comps[0].hipoteses}
    assert hip["Ações na envoltória"].igual is True and "só verticais" in hip["Ações na envoltória"].tqs
    assert not any("inclui vento" in a for a in avisos)


def test_ler_tev_planta(tmp_path):
    (tmp_path / "Tipo" / "VIGAS").mkdir(parents=True)
    t, av = cv.ler_tev_planta(tmp_path, "Tipo")
    assert t is None and "TEV" in av[0]
    (tmp_path / "Tipo" / "VIGAS" / "PRJ-0001.TEV").write_text(_tev(), encoding="latin-1")
    t, av = cv.ler_tev_planta(tmp_path, "Tipo")
    assert t is not None and t.portico and av == []
