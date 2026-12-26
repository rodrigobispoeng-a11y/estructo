"""Fatia de pilares (19/11/2026): pilar de lance isolado, seção retangular, do modelador à emissão.

Caso: «Fundação» na cota 0 e «Térreo» na cota 3,00 (pé-direito 3,00 m); pilares P1 em (0; 0) e P2 em (5; 0), 50 × 20
(50 cm na direção x, a da viga), que nascem na fundação; viga V1 20 × 50 de (0; 0) a (5; 0), sem peso próprio, com
30 kN/m permanentes lançados. Concreto C30, CA-50, pórtico espacial com os critérios padrão, sem as ações horizontais (D-368).

Oráculos à mão (sem o código):
- equilíbrio do pórtico na ELU1 = 1,4·G (NBR 8681, permanentes desfavoráveis em grupo): N no topo de cada pilar =
  1,4·qL/2 = 105 kN (simetria); N na base = 105 + 1,4·25·(0,50·0,20)·3,00 = 115,5 kN (peso próprio do pilar,
  γ = 25 kN/m³); cortante constante no lance V = (M_topo − M_base)/ℓ; ΣH = 0 entre os dois pilares; momentos iguais e
  de sinal trocado (simetria). O pórtico em si (rigidez, molas, trechos rígidos) é validado pela frente de análise
  (CT-D1); aqui só o equilíbrio;
- 2ª ordem local na direção y (menor dimensão, h = 0,20): λ = ℓe·√12/h = 3,00·√12/0,20 = 51,96 > λ1 = 35 (15.8.2,
  sem momento de 1ª ordem nessa direção, αb = 1); pilar-padrão com curvatura aproximada (15.8.3.3.2):
  ν = Nd/(Ac·fcd), 1/r = 0,005/[h·(ν + 0,5)] ≤ 0,005/h; M1d,mín = Nd·(0,015 + 0,03·h) (11.3.3.4.3);
  Md,tot = M1d,mín + Nd·ℓe²/10·(1/r), com o maior Nd do lance (a base, a favor da segurança);
- direção x (h = 0,50): λ = 3,00·√12/0,50 = 20,8 < 35, sem 2ª ordem; Md = o momento de 1ª ordem do topo;
- seção no topo (flexo-compressão reta em torno de y): diagrama retangular simplificado da 17.2.2 (0,8x, 0,85fcd),
  εcu = 3,5 ‰, aço elastoplástico (Es = 210 GPa, fyd = 500/1,15 MPa); barras a c + φt + φℓ/2 das faces; MRd(Nd) por
  bisseção na linha neutra; deve cobrir o Md do topo (o motor usa a parábola-retângulo, um pouco mais conservadora);
- As ≥ As,mín = máx(0,15·Nd/fyd; 0,4 %·Ac) (17.3.5.3.1); estribo (18.4.3): φt ≥ máx(5; φℓ/4) e
  s ≤ mín(20 cm; menor dimensão; 12φℓ).
"""
from __future__ import annotations

import math

import pytest

from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto
from estructo.modelo import elementos as el

from test_grelha_pavimento import _pilar

# D-2238: oráculos com a carga da viga inteira no trecho deformável (padrão anterior)
pytestmark = pytest.mark.usefixtures("carga_viga_no_rigido_antes_d2238")

Q, L, LP = 30.0, 5.0, 3.0
B, H = 0.50, 0.20                    # pilar: 50 cm em x, 20 cm em y
FCK = 30.0
FCD = FCK * 1000 / 1.4               # kPa
FYD = 500e3 / 1.15                   # kPa
N_TOPO = 1.4 * Q * L / 2
N_BASE = N_TOPO + 1.4 * 25.0 * B * H * LP


def caso():
    ed = Edificio("Fatia pilar", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                           Pavimento("Térreo", 3.0, 3.0, "Tipo")])
    proj = Projeto(edificios=[ed])
    proj.obra = Obra("Fatia pilar", autores=["A"])
    fund, ter = ed.pavimentos
    for i, x in enumerate((0.0, L), start=1):
        _pilar(ed, f"P{i}", x, 0.0, fund, fund, b=B, h=H)
    v = el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (L, 0.0)], sem_peso_proprio=True)
    v.cargas.append(el.CargaAplicada(valor=Q, descricao="parede"))
    ter.vigas.append(v)
    # D-368: o vento e o desaprumo vêm ligados no padrão desde 29/11/2026; os oráculos à mão deste caso são só com as
    # cargas verticais (ELU1 = 1,4·G), então o caso desliga as ações horizontais
    proj.criterios.append(Criterio("analise_acoes_horizontais", 0.0, "edifício", ed.id))
    # D-188 (29/11/2026): o arranjo 6 φ12,5 que `test_verificar_secao_pilar` e `test_grampo_editor_pilar` tomam como
    # dado (oráculos à mão sobre essas barras) sai do pórtico com a ligação P1 só à flexão; o caso fixa esse pórtico
    proj.criterios.append(Criterio("portico_p1_fator_torcao", 0.0, "edifício", ed.id))
    # D-1662 (11/12/2026): idem com o eixo da viga no centroide (com o eixo no plano do piso, padrão desde a VI.10b3b, o
    # topo do pilar engasta mais e o arranjo passa a 8 barras)
    proj.criterios.append(Criterio("portico_viga_no_plano_do_piso", 0.0, "edifício", ed.id))
    # D-1080 (05/12/2026): o padrão passou à rigidez κ aproximada (15.8.3.3.3, como o TQS); os oráculos à mão deste
    # caso (e dos testes que tomam o arranjo dele como dado) são pela curvatura aproximada, então o caso fixa a curvatura
    proj.criterios.append(Criterio("pilares_segunda_ordem_metodo", "Curvatura aproximada (15.8.3.3.2)", "edifício", ed.id))
    # D-1081: e com o M1d,mín também na seção intermediária (o arranjo e as barras tracionadas que os testes tomam
    # como dado saíram assim)
    proj.criterios.append(Criterio("pilares_minimo_so_envoltoria", False, "edifício", ed.id))
    # D-1935 (11/12/2026): a ligação P1 perpendicular à viga (padrão, como o TQS) sai para um lado da viga e deixa
    # ~10⁻⁵ kN·m fora do plano neste pórtico plano; os testes daqui conferem a simetria exata, então o caso fixa a
    # ligação ao longo da viga (a perpendicular tem o seu teste, test_portico_p1_perpendicular_d1935)
    proj.criterios.append(Criterio("portico_p1_perpendicular", 0.0, "edifício", ed.id))
    return proj, ed


@pytest.fixture(scope="module")
def processado():
    from estructo.modelo import Criterio
    from estructo.pilares import processamento as pp
    proj, ed = caso()
    # D-982 (29/11/2026): o oráculo à mão abaixo é da envoltória mínima com os pontos sobre a elipse (o padrão de
    # antes); o octógono circunscrito tem o próprio teste (test_pilar_envoltoria_octogono_pg19)
    proj.criterios.append(Criterio("pilares_envoltoria_minima_pontos", "Elipse com 24 pontos"))
    return proj, ed, pp.processar(proj, ed)


def _elu1(la, estacao):
    return next(e for e in la.esforcos if e.combinacao == "ELU1" and e.estacao == estacao)


def test_esforcos_do_portico_em_equilibrio(processado):
    _proj, _ed, proc = processado
    p1, p2 = proc.ordenados()
    assert [p1.nome, p2.nome] == ["P1", "P2"] and len(p1.lances) == len(p2.lances) == 1
    l1, l2 = p1.lances[0], p2.lances[0]
    assert l1.nivel == "Térreo" and (l1.cota_base, l1.cota_topo) == pytest.approx((0.0, LP))
    for la in (l1, l2):
        topo, base = _elu1(la, "topo"), _elu1(la, "base")
        assert topo.N == pytest.approx(N_TOPO, rel=1e-9)
        assert base.N == pytest.approx(N_BASE, rel=1e-9)
        assert topo.Vx == pytest.approx(base.Vx, rel=1e-9)                      # sem carga no lance
        assert abs(topo.My - base.My) / LP == pytest.approx(abs(topo.Vx), rel=1e-9)
        assert topo.Mx == pytest.approx(0.0, abs=1e-9) and topo.Vy == pytest.approx(0.0, abs=1e-9)
    assert _elu1(l1, "topo").Vx == pytest.approx(-_elu1(l2, "topo").Vx, rel=1e-9)           # ΣH = 0
    assert _elu1(l1, "topo").My == pytest.approx(-_elu1(l2, "topo").My, rel=1e-9)           # simetria


def test_dimensionamento_do_lance_contra_a_conta_a_mao(processado):
    from estructo.pilares.dimensionamento import cobrimento_do_pilar
    _proj, ed, proc = processado
    la = proc.ordenados()[0].lances[0]
    r = la.resultado
    assert la.ok, la.erro
    vs = r.escolha.resultado.verificadas
    # direção y: 2ª ordem local pelo pilar-padrão com curvatura aproximada, com o maior Nd do lance
    nu = N_BASE / (B * H * FCD)
    inv_r = min(0.005 / (H * (nu + 0.5)), 0.005 / H)
    md_tot_y = N_BASE * (0.015 + 0.03 * H) + N_BASE * LP ** 2 / 10 * inv_r
    assert max(abs(v.secao.mx) for v in vs) == pytest.approx(md_tot_y, rel=1e-6)
    # direção x: sem 2ª ordem (λ < 35): o máximo é o de 1ª ordem do topo
    md_x = abs(_elu1(la, "topo").My)
    assert max(abs(v.secao.my) for v in vs) == pytest.approx(md_x, rel=1e-9)
    # seção no topo pelo diagrama retangular (à mão): MRd(Nd) ≥ Md
    arr = r.escolha.arranjo
    phi_l, phi_t = arr.bitola_mm / 1000, r.transversal.phi_t / 1000
    c = cobrimento_do_pilar(ed, ed.pilares[0])
    a_barra = math.pi * phi_l ** 2 / 4
    xs = [-(B / 2 - c - phi_t - phi_l / 2) + i * (B - 2 * (c + phi_t + phi_l / 2)) / (arr.nx - 1)
          for i in range(arr.nx)]
    camadas = [(x, (arr.ny if i in (0, arr.nx - 1) else 2) * a_barra) for i, x in enumerate(xs)]
    assert sum(a for _x, a in camadas) == pytest.approx(arr.area, rel=1e-9)

    def esforcos(x_ln):
        y = min(0.8 * x_ln, B)
        n = m = 0.85 * FCD * H * y
        m *= B / 2 - y / 2
        for xi, a in camadas:
            eps = 0.0035 * (x_ln - (B / 2 - xi)) / x_ln
            s = max(-FYD, min(FYD, 210e6 * eps))
            n, m = n + s * a, m + s * a * xi
        return n, m
    lo, hi = 1e-3, 2.0
    for _ in range(200):
        meio = (lo + hi) / 2
        lo, hi = (lo, meio) if esforcos(meio)[0] > N_TOPO else (meio, hi)
    mrd = esforcos(lo)[1]
    assert mrd >= md_x
    assert max(v.aproveitamento for v in vs) == pytest.approx(md_x / mrd, abs=0.03)
    # armadura mínima e estribo
    assert arr.area >= max(0.15 * N_BASE / FYD, 0.004 * B * H) - 1e-12
    assert r.transversal.phi_t >= max(5.0, arr.bitola_mm / 4)
    assert r.transversal.s <= min(200.0, H * 1000, 12 * arr.bitola_mm) + 1e-9


def test_tabela_de_resultados(processado):
    from estructo.pilares import processamento as pp
    _proj, _ed, proc = processado
    linhas = pp.linhas(proc)
    assert [ln[0] for ln in linhas] == ["P1", "P2"]
    nome, nivel, secao, nd, mx, my, armadura, *_resto, situacao = linhas[0]
    assert (nivel, secao, situacao) == ("Térreo", "50 × 20", "OK")
    assert nd == pytest.approx(N_BASE) and my == pytest.approx(abs(_elu1(proc.ordenados()[0].lances[0], "topo").My))
    assert armadura.endswith(f"ø{proc.ordenados()[0].lances[0].resultado.escolha.arranjo.bitola_mm:g}".replace(".", ","))


def test_detalhe_dimensionado_editado_verificado_na_folha_e_emitido(processado, tmp_path):
    """Detalhar com o processamento → «P1=P2 Lance 1» com a armação dimensionada e a numeração do modelo do lance
    (N1 longitudinal, N2 estribo, depois os grampos) → editar → Verificar → folha «Armação de pilares» → emissão."""
    import ezdxf

    from estructo.aplicacoes import detalhar as dt
    from estructo.desenho import arvore_detalhes as ad
    from estructo.desenho import emitir as emt
    from estructo.desenho import verificacao as vf
    from estructo.modelo import comandos as cmd
    from estructo.modelo import emissao as em
    proj, ed, proc = processado
    hist = cmd.Historico(proj)
    from estructo.modelo import Criterio
    # critério «igualar pilares iguais» (Eng. Rodrigo, 19/11/2026): desligado por padrão, um detalhe por pilar
    assert sorted(d.nome for d in dt.gerar(proj, ed, ("pilares",), proc)[0]) == ["P1", "P2"]
    proj.criterios.append(Criterio("pilares_igualar_iguais", True, "edifício", ed.id))
    res = dt.detalhar(proj, ed, ("pilares",), pilares=proc)
    assert res.novos == ["P1=P2"], res.resumo()
    hist.executar(res.diferenca)
    doc = next(d for d in ed.documentos if d.tipo == "armadura_pilar")
    assert doc.aplicacao["titulo"] == "P1=P2 Lance 1" and doc.multiplicador == 2
    pos = doc.aplicacao["dados"]["armacao"]["posicoes"]
    arr = proc.ordenados()[0].lances[0].resultado.escolha.arranjo
    # D-581 (pedido do Eng. Rodrigo de 26/11/2026 23h07): o pilar sem fundação lançada ganha o arranque, N1
    assert [p["tipo"] for p in pos][:3] == ["arranque", "longitudinal", "estribo"] and [p["numero"] for p in pos] == list(
        range(1, len(pos) + 1))
    assert (pos[1]["quantidade"], pos[1]["bitola_mm"]) == (arr.n_barras, arr.bitola_mm)     # por pilar; «(X2)» na tabela
    hist.executar(vf.alterar_detalhe(ed, doc.id, objetos=list(doc.objetos)))
    assert doc.verificacao == vf.EDITADA
    hist.executar(vf.verificar(ed, doc.id))
    assert vf.travado(doc)
    folha = em.Folha("Det. arm. pilares", "Armação de pilares", "A1", "")
    ed.folhas.append(folha)
    r = ad.puxar_com_continuacao(ed, folha.id, [doc.id], max_folhas=2)
    assert not r.nao_couberam
    hist.executar(r.diferenca)
    em.salvar_folha(folha)
    saida = emt.emitir(proj, ed, [folha.id], tmp_path, "19/11/2026")
    assert sorted(p[-3:].lower() for p in saida.arquivos) == ["dxf", "pdf"]
    assert saida.folhas[0].status == em.EMITIDA
    dxf = next(p for p in saida.arquivos if p.lower().endswith(".dxf"))
    camadas = {e.dxf.layer for b in ezdxf.readfile(dxf).blocks if "P1" in b.name for e in b}
    assert {"FERRO", "TEXTARM", "TITULOS", "HACHURA"} <= camadas
    # o mesmo processamento refeito não muda o detalhe (verificado fica, sem marca de desatualizado)
    res2 = dt.detalhar(proj, ed, ("pilares",), pilares=proc)
    assert res2.iguais == ["P1=P2"] and not res2.desatualizados


def test_janela_principal_dimensiona_e_mostra_os_resultados(qtbot):
    """Dimensionamento › Pilares › Dimensionar pelo comando da faixa de opções: guarda o processamento do edifício,
    põe os avisos PIL- na Central e abre a tabela com uma linha por lance."""
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import resultados_pilares as rp
    proj, ed = caso()
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(proj)
    j._edificio_de_trabalho = lambda: ed
    j.registro.executar("dimensionamento.pilares.processar")
    proc = j.processamentos_pilares.get(ed.id)
    assert proc is not None and all(p.ok for p in proc.pilares.values())
    assert j.janela_resultados_pilares.tabela.rowCount() == len(rp.linhas(proc)) == 2
