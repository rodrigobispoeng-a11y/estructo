"""T.12d (27/11/2026): blocos sobre estacas do TQS × do Estructo, por bloco. Sem Qt.

Mesma regra da T.12a e da T.12c: o TQS é referência de comparação, não gabarito; tolerâncias v1
(`docs/validacao/TOLERANCIAS.md`) e quadro das hipóteses.

Equivalência das grandezas:
- Geometria (item 1, 1 mm; número de estacas igual): número e diâmetro das estacas, menor e maior dimensão do bloco
  em planta (Xbl × Ybl do TQS; retângulo envolvente do contorno do Estructo) e altura.
- Carga do pilar no bloco, característica (item 5, reações individuais; piso físico = 0,5 % do maior Nk do edifício):
  TQS FZ máx e mín da `ESPACIAL\\PORLID.TXT` (a envoltória que o TQS passa às fundações, sem majorar) × Estructo, a
  maior e a menor soma de N dos pilares do bloco nas combinações características. As combinações dos dois lados
  diferem quando o TQS tem vento: isso vai para as hipóteses.
- Aço necessário (D-1883/D-1884, placar): o As principal calculado do TQS («Prin.X: 1.5 = 3 {10.0 C/ 25.0(d)}»: o 1º
  número, cm², antes da escolha das barras) × o As calculado do Estructo (`armacao.Necessidades`, antes do detalhe).
  Armadura «(c)» concentrada sobre as estacas: o tirante de UMA linha (Blévot dá Prin.X por lado: B1 da OBRA-4, 4
  estacas, 29,8 cm² = 10 ø20 por lado) × a maior faixa do Estructo na direção; «(d)» distribuída na largura: o total ×
  o maior entre a soma das faixas, a malha uniforme e a de distribuição do Estructo na direção. Bloco de 1 estaca
  fica informativo (o TQS dá a mínima; o Estructo arma o fendilhamento, D-250).
- Sapatas (D-1884): As,det da tabela «Armaduras Calculadas» da DIMSAP.LST (a área necessária que vai ao detalhamento,
  cm² na largura toda, sentido X = barras paralelas a X) × a área requerida da malha inferior do Estructo
  (`conferencia_armadura.exigencias_sapata`, maior das combinações, max(As, As,mín)).
- Informativos: Fmx (= FEq / estacas, a estaca mais solicitada com o momento convertido em força equivalente, Blévot)
  × a maior reação de estaca do Estructo nas combinações características; as armaduras principais dos dois lados
  (métodos diferentes: bielas de Blévot no TQS, treliça do Estructo).

Unidades internas (ADR-0001): kN, m; tf → kN pelo fator do caso (D-17).
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo.tqs import normalizar_nome
from estructo.tqs import resultados_fundacoes as rf
from estructo.tqs import resultados_pilares as rp
from estructo.tqs.comparar_vigas import (FORA, INFO, OK, SEM_PAR, TOL_AS, ComparacaoViga, Hipotese, Linha, avaliar,
                                        limite)
from estructo.unidades import KN_POR_TF

TOL_REACAO = (0.01, 0.005, 0.0)       # item 5
TOL_GEOM_CM = 0.1                     # item 1
ARRED_TF = 0.005                      # PORLID com 2 casas (tf)
FAMILIAS_PRINCIPAIS = ("inferior", "faixa", "lado", "x", "y")


@dataclass(frozen=True)
class BlocoEstructo:
    nome: str
    estacas: int | None = None
    phi_estaca_cm: float | None = None
    dim_cm: tuple[float, float] | None = None     # menor e maior dimensão do retângulo envolvente
    altura_cm: float | None = None
    nk_max: float | None = None                   # kN, soma de N dos pilares, combinações características
    nk_min: float | None = None
    r_estaca_max: float | None = None             # kN, maior reação de estaca nas características
    armadura: str = ""
    situacao: str = ""
    # D-1884: As calculado (cm²) por direção «x»/«y»: a maior faixa (tirante de uma linha) e o total na largura
    as_linha: dict | None = None
    as_total: dict | None = None


def _txt(x: float) -> str:
    return f"{x:g}".replace(".", ",")


def blocos_do_estructo(proc) -> dict[str, BlocoEstructo]:
    """{nome: BlocoEstructo} do `ProcessamentoBlocos`."""
    from estructo.fundacoes.blocos.armacao import em_grade
    from estructo.fundacoes.blocos.cargas import CARACTERISTICA
    saida = {}
    for b in proc.blocos.values():
        r = b.resultado
        kw = {}
        if r is not None:
            bl = r.bloco
            xs = [p[0] for p in bl.contorno]
            ys = [p[1] for p in bl.contorno]
            kw.update(estacas=len(bl.estacas), altura_cm=bl.altura * 100,
                      phi_estaca_cm=max(e.diametro for e in bl.estacas) * 100,
                      dim_cm=tuple(sorted(((max(xs) - min(xs)) * 100, (max(ys) - min(ys)) * 100))))
        caract = [c for c in b.combinacoes if c.finalidade == CARACTERISTICA]
        nks = [sum(e.N for e in c.carregamento.esforcos.values()) for c in caract]
        if nks:
            kw.update(nk_max=max(nks), nk_min=min(nks))
        if r is not None and r.envoltoria is not None:
            rs = [x.normal for c in caract if c.nome in r.envoltoria.por_combinacao
                  for x in r.envoltoria.por_combinacao[c.nome].estacas]
            if rs:
                kw["r_estaca_max"] = max(rs)
        if b.armacao is not None:
            ps = [p for p in b.armacao.pecas if p.familia.split()[0] in FAMILIAS_PRINCIPAIS]
            kw["armadura"] = "; ".join(f"{p.familia}: {p.quantidade * p.grupos} ø{_txt(p.bitola)}" for p in ps)
        nec = getattr(b, "necessidades", None)
        if nec is not None:
            # D-2446: a malha uniforme só arma o bloco fora de grade, o flexível e o que não coube em faixas (D-2077)
            faixas = r is not None and em_grade(r.bloco) and not nec.flexivel and not (
                b.armacao is not None and any("(D-2077)" in a for a in b.armacao.avisos))
            kw.update(aco_necessario(nec, uniforme=not faixas))
        kw["situacao"] = "atende" if b.ok else (b.erro or "não atende")
        saida[b.nome] = BlocoEstructo(b.nome, **kw)
    return saida


def aco_necessario(nec, uniforme: bool = True) -> dict:
    """{"as_linha": {d: cm²}, "as_total": {d: cm²}} de uma `blocos.armacao.Necessidades` (D-1884): a maior faixa de
    tirantes na direção (barras paralelas a d) e o total na largura (soma das faixas, malha uniforme ou de
    distribuição, o maior). Sem `uniforme` (bloco armado em faixas, D-2446) a malha uniforme não entra."""
    linha, total = {}, {}
    for d in ("x", "y"):
        fx = [f.as_cm2 for f in nec.faixas if f.direcao == d]
        linha[d] = max(fx, default=0.0)
        total[d] = max(sum(fx), getattr(nec, f"as_uniforme_{d}") if uniforme else 0.0, getattr(nec, f"as_dist_{d}"))
    return {"as_linha": linha, "as_total": total}


def _aco_principal(lin, t: rf.BlocoTQS, e: BlocoEstructo | None) -> None:
    """D-1883/D-1884: As principal calculado do TQS × do Estructo, por direção (grupo «Aço necessário»)."""
    um = t.estacas == 1
    for a in t.armaduras:
        if not a.nome.startswith("Prin"):
            continue
        d = a.nome[-1].lower() if a.nome[-1] in "XY" else "x"
        # D-2444: no CEB-FIP (7 a 24 estacas) o «(c)» listado é o total de todas as linhas da direção
        conc = a.distribuicao == "c" and not t.ceb_fip
        rot = f"Principal {d.upper()} ({'uma linha, concentrada' if conc else 'total, distribuída'})"
        if t.ceb_fip and a.distribuicao == "c":
            rot = f"Principal {d.upper()} (total das linhas, CEB-FIP)"
        fonte = None if e is None else (e.as_linha if conc else e.as_total)
        ve = None if fonte is None else fonte.get(d)
        if um or ve is None:
            lin("Aço necessário", rot, "cm²", a.as_cm2, ve, SEM_PAR if e is None else INFO,
                "informativo: bloco de 1 estaca (mínima no TQS, fendilhamento no Estructo)" if um else
                "informativo: sem As calculado no Estructo")
            continue
        lin("Aço necessário", rot, "cm²", a.as_cm2, ve, avaliar(ve, a.as_cm2, TOL_AS, 0.0),
            f"item 13 (±{limite(a.as_cm2, TOL_AS, 0.0):.2f} cm²)".replace(".", ","))


def comparar_bloco(t: rf.BlocoTQS | None, carga: rf.CargaFundacao | None, e: BlocoEstructo | None, nk_max_grupo: float,
                   fator: float = KN_POR_TF) -> ComparacaoViga:
    nome = t.nome if t is not None else carga.elemento
    comp = ComparacaoViga(nome)
    if e is None:
        comp.avisos.append(f"{nome}: sem par no processamento do Estructo")

    def lin(grupo, grandeza, un, vt, ve, sit=INFO, crit="", txt_t="", txt_e=""):
        comp.linhas.append(Linha(nome, None, grupo, grandeza, un, vt, ve, txt_t, txt_e, sit, crit))

    if t is not None:
        if t.estacas is not None:
            ve = e.estacas if e else None
            lin("Geometria", "Estacas", "", None, None, INFO if ve is None else (OK if ve == t.estacas else FORA),
                "" if ve is None else "igual", str(t.estacas), "" if ve is None else str(ve))
        for rot, vt, ve in (("Diâmetro da estaca", t.phi_estaca_cm, e.phi_estaca_cm if e else None),
                            ("Altura", t.altura_cm, e.altura_cm if e else None)):
            if vt is not None:
                lin("Geometria", rot, "cm", vt, ve, INFO if ve is None else
                    (OK if abs(ve - vt) <= TOL_GEOM_CM + 1e-9 else FORA), "" if ve is None else "item 1 (±1 mm)")
        if t.xbl_cm is not None and t.ybl_cm is not None:
            dt = sorted((t.xbl_cm, t.ybl_cm))
            de = e.dim_cm if e and e.dim_cm else (None, None)
            for i, rot in enumerate(("Planta: menor dimensão", "Planta: maior dimensão")):
                lin("Geometria", rot, "cm", dt[i], de[i], INFO if de[i] is None else
                    (OK if abs(de[i] - dt[i]) <= TOL_GEOM_CM + 1e-9 else FORA),
                    "" if de[i] is None else "item 1 (±1 mm; retângulo envolvente)")
    arred = ARRED_TF * fator
    if carga is not None:
        for rot, vt, ve in (("Nk máx no bloco", carga.fz_max, e.nk_max if e else None),
                            ("Nk mín no bloco", carga.fz_min, e.nk_min if e else None)):
            t_kn = vt * fator
            if ve is None:
                lin("Cargas", rot, "kN", t_kn, None, SEM_PAR if e is None else INFO)
            else:
                lin("Cargas", rot, "kN", t_kn, ve, avaliar(ve, t_kn, TOL_REACAO, nk_max_grupo, arred),
                    f"item 5 (±{limite(t_kn, TOL_REACAO, nk_max_grupo, arred):.2f} kN)".replace(".", ","))
    if t is not None:
        _aco_principal(lin, t, e)
        if t.fmx_tf is not None:
            lin("Cargas", "Estaca mais solicitada (TQS: FEq/n)", "kN", t.fmx_tf * fator, e.r_estaca_max if e else None,
                INFO, "informativo: o TQS converte o momento em força equivalente (Blévot)")
        if t.fmn_tf is not None:
            lin("Cargas", "Estaca menos solicitada (TQS)", "kN", t.fmn_tf * fator, None, INFO, "informativo")
        for c in t.casos:
            lin("Cargas", f"Caso {c.caso} ({c.papel}) do TQS: Nk; Mxk; Myk", "kN", c.nk_tf * fator, None, INFO,
                f"Mxk {_txt(round(c.mxk_tfm * fator, 2))}; Myk {_txt(round(c.myk_tfm * fator, 2))} kN·m")
        principais = [a for a in t.armaduras if a.nome.startswith("Prin")]
        for i, a in enumerate(principais or [None]):
            lin("Armadura", "Principal" if len(principais) < 2 else f"Principal {a.nome[-1]}", "cm²",
                a.as_cm2 if a else None, None, INFO, "informativo: métodos diferentes",
                f"{a.nome} {a.texto}" if a else "", (e.armadura or e.situacao) if (e and i == 0) else "")
        for a in t.armaduras:
            if not a.nome.startswith("Prin"):
                lin("Armadura", a.nome, "cm²", a.as_cm2, None, INFO, "informativo", a.texto)
        comp.avisos.extend(f"{nome} (TQS): {x}" for x in t.avisos)
    if e is not None and e.situacao and e.situacao != "atende":
        comp.avisos.append(f"{nome} (Estructo): {e.situacao}")
    comp.hipoteses = [
        Hipotese("Método", "Bielas de Blévot, bloco rígido (CAD/Fundações)",
                 "Treliça espacial (bielas e tirantes) e reações do bloco rígido com 6 g.l.", igual=False),
        Hipotese("Cargas no bloco", "Envoltória ELU2 do pórtico passada às fundações, sem majorar (PORLID)",
                 "Combinações características dos critérios do projeto", igual=False),
        Hipotese("Estaca mais solicitada", "FEq / n (momento convertido em força equivalente)",
                 "Reação de cada estaca pelo bloco rígido", igual=False),
    ]
    return comp


def ler_fundacoes(pasta) -> tuple[dict, dict, list[str]]:
    """(blocos da BLOCO.LST, cargas da PORLID.TXT, avisos)."""
    avisos, saida = [], []
    for partes, leitor in ((("FUNDAC", "BLOCO.LST"), rf.ler_bloco_lst), (("ESPACIAL", "PORLID.TXT"), rf.ler_porlid)):
        arq = rp.arquivo(pasta, *partes)
        if arq is None:
            avisos.append("\\".join(partes) + " não encontrado na pasta do TQS")
            saida.append({})
            continue
        try:
            saida.append(leitor(rp.ler_texto(arq)))
        except (OSError, ValueError) as erro:
            avisos.append(f"{arq.name} não lido ({erro})")
            saida.append({})
    if not saida[0] and not saida[1]:
        raise ValueError("a pasta não tem resultados de fundações do TQS (FUNDAC\\BLOCO.LST ou ESPACIAL\\PORLID.TXT): "
                         "processe as fundações no TQS")
    return saida[0], saida[1], avisos


def tem_resultados_de_fundacoes(pasta) -> bool:
    return bool(pasta) and (rp.arquivo(pasta, "FUNDAC", "BLOCO.LST") is not None
                            or rp.arquivo(pasta, "ESPACIAL", "PORLID.TXT") is not None)


def comparar_edificio(blocos: dict, cargas: dict, estructo: dict[str, BlocoEstructo],
                      fator: float = KN_POR_TF) -> tuple[list[ComparacaoViga], list[str]]:
    from estructo.desenho.montagem import chave_natural
    est = {normalizar_nome(k): v for k, v in estructo.items()}
    nomes = sorted(set(blocos) | set(cargas), key=chave_natural)
    nk_max = max((c.fz_max * fator for c in cargas.values()), default=0.0)
    comps = [comparar_bloco(blocos.get(n), cargas.get(n), est.get(normalizar_nome(n)), nk_max, fator) for n in nomes]
    tqs = {normalizar_nome(n) for n in nomes}
    so = sorted((k for k in estructo if normalizar_nome(k) not in tqs), key=chave_natural)
    return comps, ([f"Blocos só no Estructo: {', '.join(so)}"] if so else [])


# --- sapatas (D-1884) ----------------------------------------------------------------------------------------------
def sapatas_do_estructo(proc) -> dict[str, dict]:
    """{nome: {"X": cm², "Y": cm², "situacao": texto}} do `ProcessamentoSapatas`: a área requerida da malha inferior
    (barras paralelas a x / a y), a maior das combinações (`motor.envoltoria`, chave «exigido»)."""
    saida = {}
    for s in proc.sapatas.values():
        r = s.resultado
        env = ((getattr(r, "motor", None) or {}).get("envoltoria") or {}) if r is not None else {}
        exig = env.get("exigido") or {}
        item = {"situacao": "atende" if s.ok else (s.erro or "não atende")}
        for d in ("x", "y"):
            v = exig.get(f"inferior_{d}")
            if v is not None:
                item[d.upper()] = float(v["req"])
        saida[s.nome] = item
    return saida


def ler_sapatas(pasta) -> dict:
    """{nome: SapataTQS} da FUNDAC\\DIMSAP.LST, ou {} sem a listagem."""
    arq = rp.arquivo(pasta, "FUNDAC", "DIMSAP.LST") if pasta else None
    return rf.ler_dimsap(rp.ler_texto(arq)) if arq is not None else {}


def comparar_sapata(nome: str, t: rf.SapataTQS | None, e: dict | None) -> ComparacaoViga:
    comp = ComparacaoViga(nome)
    if e is None:
        comp.avisos.append(f"{nome}: sem par no processamento do Estructo")
    if t is None:
        comp.avisos.append(f"{nome}: sem par na DIMSAP do TQS")
        return comp
    for sentido in ("X", "Y"):
        a = t.aco.get(sentido)
        if a is None:
            continue
        rot = f"As {sentido} (barras paralelas a {sentido})"
        ve = None if e is None else e.get(sentido)
        if ve is None:
            comp.linhas.append(Linha(nome, None, "Aço necessário", rot, "cm²", a.as_necessaria, None, "", "",
                                     SEM_PAR if e is None else INFO, "informativo: sem As calculado no Estructo"))
        else:
            comp.linhas.append(Linha(nome, None, "Aço necessário", rot, "cm²", a.as_necessaria, ve, "", "",
                                     avaliar(ve, a.as_necessaria, TOL_AS, 0.0),
                                     f"item 13 (±{limite(a.as_necessaria, TOL_AS, 0.0):.2f} cm²)".replace(".", ",")))
        # D-2499: As,calc do TQS é a do maior entre Msd e Md,mín; com o Md,mín ela não se compara com a flexão
        rege = "Md,mín" if a.md_min_tfm > a.msd_tfm else "Msd"
        comp.linhas.append(Linha(nome, None, "Flexão", f"As,calc {sentido} (TQS, pelo {rege})", "cm²", a.as_calc_corr,
                                 None, "", "", INFO, f"informativo: Msd {_txt(a.msd_tfm)} e Md,mín "
                                 f"{_txt(a.md_min_tfm)} tf·m; As,mín {_txt(max(a.as_min_rho, a.as_min_crit))} cm²"))
    if e is not None and e.get("situacao") not in (None, "atende"):
        comp.avisos.append(f"{nome} (Estructo): {e['situacao']}")
    comp.hipoteses = [
        Hipotese("Método", "Sapata rígida (CAD/Fundações, DIMSAP)", "Motor do SapataCalc (CEB-70 / placa sobre molas)",
                 igual=False),
        Hipotese("Armadura mínima", "ρ sobre a seção de cálculo (Area,sec) e mínima dos critérios",
                 "ρmín·b·h da seção (NBR 6118:2023, 17.3.5.2.1)", igual=False),
    ]
    return comp


def comparar_sapatas(tqs: dict, estructo: dict[str, dict]) -> tuple[list[ComparacaoViga], list[str]]:
    from estructo.desenho.montagem import chave_natural
    est = {normalizar_nome(k): v for k, v in estructo.items()}
    nomes = sorted(tqs, key=chave_natural)
    comps = [comparar_sapata(n, tqs[n], est.get(normalizar_nome(n))) for n in nomes]
    t = {normalizar_nome(n) for n in nomes}
    so = sorted((k for k in estructo if normalizar_nome(k) not in t), key=chave_natural)
    return comps, ([f"Sapatas só no Estructo: {', '.join(so)}"] if so else [])


__all__ = ["BlocoEstructo", "aco_necessario", "comparar_sapata", "comparar_sapatas", "ler_sapatas",
           "sapatas_do_estructo", "blocos_do_estructo", "comparar_bloco", "comparar_edificio", "ler_fundacoes",
           "tem_resultados_de_fundacoes"]
