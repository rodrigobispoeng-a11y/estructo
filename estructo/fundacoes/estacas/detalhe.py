"""Q.9g2: detalhe de armação da estaca pelo FundaCalc (decisão do Eng. Rodrigo de 15/11/2026, D-254: «O detalhe da
estaca é exatamente o que sai do programa fundacalc»).

Só o tradutor. O cálculo (verificação estrutural, armadura mínima) e o desenho são os do FundaCalc 1.0.1
(`estructo.fundacoes.estacas.fundacalc`, trazido sem mudar o cálculo, com os testes de oráculo dele em
`tests/fundacalc`). Daqui sai:

- `dimensionar`: o `Resultado` do FundaCalc só com a parte estrutural (sem sondagem: a carga admissível é a estrutural
  do tipo, NBR 6122:2022, tabela 4; a tração geotécnica fica zero, que só pesa se a estaca for tracionada) e a armadura
  mínima que atende (`armadura.armadura_minima`) verificada (`armadura.verificar`). Sem carga, a do FundaCalc: Padm.
- `documento`: o DXF do FundaCalc sem a tabela de aço (`gerar_dxf(com_tabelas=False)`), importado camada a camada
  para os níveis do documento (a folha leva cada nível para a camada do escritório, `saida_folha.categoria_do_nivel`),
  mais as posições do FundaCalc como ferros «só na relação» num nível desligado: a tabela é a geral da folha, pelo
  módulo único (`desenho.relacao_ferros` → `ferros.tabela_ferros`).

Sem Qt.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.fundacoes.estacas.fundacalc import armadura as arm
from estructo.fundacoes.estacas.fundacalc import calculo as calc
from estructo.fundacoes.estacas.fundacalc import dxf_armadura as dx
from estructo.fundacoes.estacas.fundacalc import parametros as pm

# tipo pelo nome do critério `estacas_tipo` (pré-moldadas ficam de fora: armadura do fabricante, NBR 9062)
TIPO_DO_NOME = {nome: chave for chave, nome in pm.NOME_TIPO.items() if chave not in pm.PRE_MOLDADAS}

# camada do DXF do FundaCalc → (número, nome do nível). O nome decide a camada do escritório na folha
# (`saida_folha.categoria_do_nivel`): FERRO → ferro; TÍTULOS → títulos; eixos e hachura do solo → indicação; o resto
# (contorno, cotas, textos de armação) → textos. «(tracejada)»: tipo de linha da camada EIXOS do FundaCalc.
NIVEL_DA_CAMADA = {
    "CONTORNO": (1, "Forma"),
    "FERRO": (2, "Armaduras"),
    "COTAS": (3, "Cotas"),
    "TEXTARM": (4, "Textos de armação"),
    "TÍTULOS": (5, "Título"),
    "EIXOS": (6, "Eixos (tracejada)"),
    "HATCH": (7, "Hachura do terreno"),
    "COTAS_N1": (8, "Cotas dos estribos"),
    "ALERTA": (9, "Alerta"),
}
N_RELACAO = 10
NOME_RELACAO = "Posições do FundaCalc (só na relação)"


@dataclass
class Estaca:
    """O que o detalhe pede da estaca (m, kN, MPa)."""
    diametro: float
    comprimento: float
    tipo: str = "Hélice contínua"
    carga: float | None = None      # kN característica no topo; None = Padm (padrão do FundaCalc)
    fck: float | None = None        # None = fck mínimo do tipo (NBR 6122:2022, tabela 4)


def _aco_da_bitola(aco: str, phi: float) -> str:
    """O aço da estaca para as bitolas dele; a que só existe em CA-60 (o ø5 do estribo helicoidal, NBR 7480 Tabela B.1)
    vai como 60A, como o bloco faz na tabela (`ArmacaoBloco.posicoes`)."""
    from estructo.desenho.ferros import BITOLAS
    if aco in BITOLAS and not any(abs(phi - b) < 1e-6 for b in BITOLAS[aco]):
        return "60A"
    return aco


def dimensionar(e: Estaca, par: pm.Parametros | None = None, disponiveis=None):
    """(resultado, verificação da armadura, parâmetros) do FundaCalc. ValueError se nenhum arranjo atende.
    `disponiveis`: bitolas do escritório (`ferros.bitolas_disponiveis`); as longitudinais do FundaCalc ficam restritas
    a elas (otimização, item 6)."""
    from estructo.desenho import ferros
    if e.tipo not in TIPO_DO_NOME:
        raise ValueError(f"tipo de estaca sem detalhe pelo FundaCalc: {e.tipo}")
    par = par or pm.Parametros()
    estaca = calc.Estaca(TIPO_DO_NOME[e.tipo], round(e.diametro * 100, 6), float(e.comprimento), fck=e.fck)
    geo = calc.geometria(estaca)
    avisos: list[str] = []
    est = calc.estrutural(estaca, geo, par, avisos)
    # sem sondagem: a admissível é a estrutural; tração geotécnica zero (só entra com a estaca tracionada)
    tracao = calc.ResultadoTracao(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, "estrutural")
    res = calc.Resultado(estaca, geo, [], None, None, est, None, est.padm, est.padm, "estrutural", None, 0.0,
                         tracao, avisos)
    cargas = arm.Cargas(fz=e.carga)
    a = arm.armadura_minima(res, arm.Armadura(), par, cargas,
                            bitolas=ferros.filtrar(arm.BITOLAS_LONGITUDINAIS, disponiveis))
    if a is None:
        raise ValueError(f"estaca Ø{e.diametro * 100:g}: nenhum arranjo de armadura atende (FundaCalc)")
    ra = arm.verificar(res, a, par, cargas)
    return res, ra, par


def pecas(res, ra, qtd: int = 1) -> list[tuple[int, float, int, int]]:
    """(marca, bitola mm, quantidade, comprimento cm) das posições do FundaCalc (`dxf_armadura.posicoes`); a posição
    de comprimento variável (N5, VAR) sai peça a peça, com os comprimentos que o FundaCalc soma no total dela."""
    saida = []
    dt = dx.detalhe(res, ra)
    for p in dx.posicoes(res, ra, qtd):
        if p.variavel:
            # os mesmos comprimentos que `posicoes` soma: estribo de raio variável no cone
            for z in dt.z_cone:
                saida.append((int(p.pos), p.phi_mm, qtd, round(2 * math.pi * dt.r_est_em(z))))
        else:
            saida.append((int(p.pos), p.phi_mm, p.quant, int(p.unit_cm)))
    return saida


def documento(e: Estaca, qtd: int = 1, nome: str | None = None, par: pm.Parametros | None = None,
              escala: int = dx.ESCALA_PADRAO, disponiveis=None, ponta: str | None = None):
    """`DocumentoDesenho` do detalhe da estaca, exatamente o DXF do FundaCalc (sem a tabela de aço dele). `ponta`: o
    texto do nível da ponta («VAR.»), `dxf_armadura.gerar_dxf`."""
    res, ra, par = dimensionar(e, par, disponiveis)
    nome = nome or f"Estacas Ø{e.diametro * 100:g}"
    return documento_de_resultado(res, ra, par, qtd, nome, escala, ponta=ponta), res, ra


def documento_de_resultado(res, ra, par: pm.Parametros, qtd: int, nome: str, escala: int = dx.ESCALA_PADRAO,
                           apoio: str = "BLOCO", cota_topo: float = 0.0, titulos: bool = True, enxuto: bool = False,
                           ponta: str | None = None, letra: str = "", quais: tuple[str, ...] = ()):
    """O `DocumentoDesenho` do DXF do FundaCalc para um resultado já verificado (`res`, `ra` de `armadura.verificar`):
    o mesmo de `documento`, para quem dimensiona a armadura por outro motor (a cortina de estacas, P.6h3, cuja armadura
    vem da flexão do MuroCalc). `titulos=False`: sem o cabeçalho do FundaCalc (a cortina põe o título dela).
    `enxuto=True` (estaca broca): sem espaçador, notas e vista da ponta (`dxf_armadura.gerar_dxf`). `letra` e `quais`: as da
    armação entre as do mesmo diâmetro (SE.8b)."""
    import io

    import ezdxf

    from estructo.desenho import documento as dd
    from estructo.desenho import importar_dxf_detalhe as imp
    from estructo.desenho.ferro_desenho import Ferro
    dados = dx.gerar_dxf(res, ra, par, qtd, "", escala, com_tabelas=False, apoio=apoio,
                         cota_topo=cota_topo, titulos=titulos, enxuto=enxuto, ponta=ponta, letra=letra, quais=quais)
    fonte = ezdxf.read(io.StringIO(dados.decode("utf-8") if isinstance(dados, bytes) else dados))
    # por camada e por conjunto do ferro (XDATA gravado pelo gerador, pedido de 23/11/2026: o ferro como conjunto)
    por_camada: dict[tuple, list] = {}
    for ent in fonte.modelspace():
        por_camada.setdefault((ent.dxf.get("layer", "0"), dx.conjunto_da(ent)), []).append(ent)
    objetos, niveis = [], {}
    for (camada, conjunto), ents in por_camada.items():
        numero, nome_nivel = NIVEL_DA_CAMADA.get(camada, (11, camada.title()))
        detalhe, _rel = imp.importar(fonte, nome, "Fundações", escala, entidades=ents, no_canto=False)
        niveis[numero] = nome_nivel
        objetos += [dd.ObjetoDesenho(numero, primitiva=p, conjunto=conjunto) for p in detalhe.primitivas]
        objetos += [dd.ObjetoDesenho(numero, anotacao=a, conjunto=conjunto) for a in detalhe.anotacoes]
    aco = f"{par.tipos[res.estaca.tipo]['fyk'] / 10:g}A"
    for marca, phi, q, c in pecas(res, ra, qtd):
        objetos.append(dd.ObjetoDesenho(N_RELACAO, ferro=Ferro(
            pontos=[(0.0, 0.0), (c / 100.0, 0.0)], bitola=phi, aco=_aco_da_bitola(aco, phi), marca=marca, quantidade=q,
            comprimento_cm=c, esquematico=True, so_relacao=True), conjunto=f"N{marca}"))
    lista = [dd.NivelDesenho(n, niveis[n]) for n in sorted(niveis)]
    lista.append(dd.NivelDesenho(N_RELACAO, NOME_RELACAO, visivel=False))
    doc = dd.DocumentoDesenho(tipo="armadura_fundacao", nome=nome, escala=escala, niveis=lista, objetos=objetos)
    a, dt = ra.armadura, dx.detalhe(res, ra)
    # geometria da armação para o 3D (frente «Detalhe de armadura em 3D», P.4e3d2c): cm, como o `Detalhe` do FundaCalc
    dados = {"d": dt.d, "L": dt.L, "comp": dt.comp, "arranque": dt.arranque, "r_est": dt.r_est, "r_bar": dt.r_bar,
             "cone": dt.cone, "r_ponta": dt.r_ponta, "n_estribos": dt.n_estribos, "z_est": list(dt.z_est), "y_x": list(dt.y_x),
             "z_cone": list(dt.z_cone), "n_barras": a.n_barras, "phi_l": a.phi_l_mm, "phi_t": a.phi_t_mm,
             "s": a.s_cm, "cobrimento": a.cobrimento_cm, "aco": aco, "phi_anel": dx.PHI_ANEL,
             "x_altura": dx.X_ALTURA, "x_perna": dx.X_PERNA}
    tubulao = getattr(res, "tubulao", None)
    if tubulao is not None:                                # SE.6d: a base alargada, para o 3D (m)
        dados["tubulao"] = {"fuste": tubulao.fuste, "base": tubulao.base, "comprimento": tubulao.comprimento, "altura_base": tubulao.altura_base,
                            "rodape": tubulao.rodape}
    doc.aplicacao = {"tipo": "estaca", "formato": "FundaCalc", "escala": escala, "dados": dados}
    return doc
