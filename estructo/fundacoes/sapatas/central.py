"""P.6i3d5a: avisos das sapatas para a Central de avisos e erros (P.13, `estructo.avisos`; contrato em
`docs/interface/CENTRAL-AVISOS.md`). Sem Qt.

`avisos_de_sapatas(projeto, edificio, resultados)`: {id da sapata: `calculo.ResultadoSapata`}; uma linha por código e
por sapata, com o pior caso na mensagem. Gravidade pela regra do Eng. Rodrigo (13/11/2026): erro quando o resultado
não serve como está; aviso quando serve mas pede atenção ou falta dado.

Códigos (estáveis):
- SAP-01 erro: área comprimida abaixo do mínimo (NBR 6122:2022, 7.6.2) ou sem contato (tração, resultante fora).
- SAP-02 erro: pressão de borda acima da σadm (7.6.2; 6.3.2 com o vento principal).
- SAP-03 aviso: pressão no solo não verificada (sem σadm ou sem a cota de apoio Df).
- SAP-04 erro: flexão sem solução, x/d acima do limite ou espaçamento livre abaixo do mínimo.
- SAP-05 aviso: flexão fora do domínio do CEB-70 (h/2 ≤ c ≤ 2h) ou concentração na flexível não verificada.
- SAP-06 erro: cortante numa direção acima de VRd1 (NBR 6118:2023, 19.4.1).
- SAP-07 erro: punção acima do resistente (contorno C ou C′).
- SAP-08 aviso: punção não verificada (bordas opostas, C′ cortado com o pilar em outra borda).
- SAP-09 aviso: sapata sem resultado de cálculo.
- SAP-10 aviso: cálculo não disponível para esta sapata (associada, base não retangular).
- SAP-11 aviso: sem combinação de cálculo (ELU): flexão, cortante e punção não verificadas.
- SAP-12 erro: associada (motor do SapataCalc, Q.9g4): bielas, pressão de contato do pilar, ancoragem, arranque,
  fendilhamento, geometria da trapezoidal ou tração local no pilar não atende (flexão, cortante e punção usam SAP-04, SAP-06 e SAP-07).
- SAP-13 aviso: associada: item estrutural não verificado pelo SapataCalc (com o motivo dele).
- SAP-14 aviso: sapata flexível calculada na base rígida porque faltam as molas da placa (sem sondagem no edifício, sem
  Df ou sondagem que não dá E e ν abaixo de Df); com o motivo do SapataCalc.
"""
from __future__ import annotations

from estructo import avisos as av


def _n(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def avisos_de_sapata(nome: str, ident: str, pavimento_id, ponto, r) -> list[av.Aviso]:
    def aviso(codigo, gravidade, texto):
        return av.Aviso(codigo, gravidade, f"{nome}: {texto}", ident, av.SAPATAS, pavimento_id, ponto)

    if r is None:
        return [aviso("SAP-09", av.AVISO, "sapata sem resultado de cálculo.")]
    if r.erro is not None:
        return [aviso("SAP-10", av.AVISO, f"cálculo não disponível ({r.erro}).")]
    saida = []
    area = [(s, v) for s in r.solo for v in s.verificacoes[:1] if v.atende is False]
    if area:
        s, v = min(area, key=lambda t: t[1].valor or 0.0)
        texto = (f"sem contato na combinação {s.combinacao.nome} ({s.motivo})" if s.contato is None else
                 f"área comprimida {_n(100 * v.valor, 1)} % < {_n(100 * v.limite, 1)} % na combinação "
                 f"{s.combinacao.nome}")
        saida.append(aviso("SAP-01", av.ERRO, texto + f"{'' if len(area) == 1 else f' (e mais {len(area) - 1})'} "
                                                      "(NBR 6122:2022, 7.6.2)."))
    pressao = [(s, s.verificacoes[1]) for s in r.solo if len(s.verificacoes) > 1]
    ruins = [(s, v) for s, v in pressao if v.atende is False]
    if ruins:
        s, v = max(ruins, key=lambda t: t[1].valor / t[1].limite)
        saida.append(aviso("SAP-02", av.ERRO, f"pressão de borda {_n(v.valor, 1)} kPa > {_n(v.limite, 1)} kPa na "
                                              f"combinação {s.combinacao.nome} ({v.fonte})."))
    sem = [s for s, v in pressao if v.atende is None and s.natureza == "característica" and s.contato is not None]
    if sem:
        motivo = sem[0].motivo or "informe a tensão admissível da sapata"
        saida.append(aviso("SAP-03", av.AVISO, f"pressão no solo não verificada: {motivo}."))
    if not r.elu:
        saida.append(aviso("SAP-11", av.AVISO, "sem combinação de cálculo (ELU): flexão, cortante e punção não "
                                               "verificadas."))
    falhas, fora, cortes, pun, pun_nv = [], [], [], [], []
    for e in r.elu:
        f = e.flexao
        if f is None:
            continue
        if f.flexao_atende is False:
            falhas.append(e.combinacao)
        if f.avisos:
            fora.append(f.avisos[0])
        cortes += [(e.combinacao, c) for c in f.cortes if not c.atende]
        if e.puncao is not None:
            for k in (e.puncao.c, e.puncao.c1):
                if k is not None and k.atende is False:
                    pun.append((e.combinacao, k))
                elif k is not None and k.atende is None:
                    pun_nv.append(k.motivo)
    if falhas:
        saida.append(aviso("SAP-04", av.ERRO, f"flexão não atende na combinação {falhas[0]} (x/d acima do limite ou "
                                              "espaçamento livre abaixo do mínimo; aumente h ou a bitola)."))
    if fora:
        saida.append(aviso("SAP-05", av.AVISO, f"{fora[0]}."))
    if cortes:
        nome_c, c = max(cortes, key=lambda t: t[1].V / t[1].VRd1)
        saida.append(aviso("SAP-06", av.ERRO, f"cortante VSd = {_n(c.V, 1)} kN > VRd1 = {_n(c.VRd1, 1)} kN em "
                                              f"{c.eixo} = {_n(c.s, 3)} m na combinação {nome_c} (NBR 6118:2023, "
                                              "19.4.1)."))
    if pun:
        nome_p, k = max(pun, key=lambda t: t[1].tau_sd / t[1].tau_rd)
        saida.append(aviso("SAP-07", av.ERRO, f"punção no contorno {k.nome}: τSd = {_n(k.tau_sd / 1000, 3)} MPa > "
                                              f"τRd = {_n(k.tau_rd / 1000, 3)} MPa na combinação {nome_p}."))
    if pun_nv:
        saida.append(aviso("SAP-08", av.AVISO, f"punção não verificada: {pun_nv[0]}."))
    if r.motor is not None:
        if r.motor.get("sem_molas"):
            saida.append(aviso("SAP-14", av.AVISO, "sapata flexível calculada na base rígida (a placa sobre molas pede "
                               f"a sondagem e Df): {r.motor['sem_molas']}."))
        saida += _avisos_do_motor(r.motor["verificacoes"], aviso)
    return saida


def _avisos_do_motor(verificacoes, aviso) -> list:
    """Q.9g4: um aviso por código com a primeira ocorrência (o texto é o do SapataCalc)."""
    from estructo.fundacoes.sapatas.calculo import ITENS_PUNCAO
    saida, vistos = [], set()
    for comb, item, _estado, atende, detalhe, _fonte in verificacoes:
        if atende is True:
            continue
        if atende is None:
            codigo, grav = "SAP-13", av.AVISO
        elif item in ("Flexão e armaduras", "Armadura superior (tração no topo)"):
            codigo, grav = "SAP-04", av.ERRO
        elif item.startswith("Cortante"):
            codigo, grav = "SAP-06", av.ERRO
        elif item in ITENS_PUNCAO or item.startswith("Punção"):
            codigo, grav = "SAP-07", av.ERRO
        else:
            codigo, grav = "SAP-12", av.ERRO
        if codigo in vistos:
            continue
        vistos.add(codigo)
        texto = f"{item} {'não verificado' if atende is None else 'não atende'} na combinação {comb}: {detalhe}"
        saida.append(aviso(codigo, grav, texto if texto.endswith(".") else texto + "."))
    return saida


def avisos_de_sapatas(projeto, edificio, resultados) -> list[av.Aviso]:
    """Todas as sapatas do edifício; sapata fora de `resultados` vira SAP-09. `projeto` fica na assinatura comum."""
    from estructo.modelo.sapatas import contorno_na_planta
    saida = []
    for pav in edificio.pavimentos:
        for s in getattr(pav, "sapatas", ()):
            pts = contorno_na_planta(s) if s.contorno else [tuple(s.origem)]
            ponto = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
            saida += avisos_de_sapata(f"{s.nome} ({pav.nome})", s.id, pav.id, ponto, (resultados or {}).get(s.id))
    return saida
