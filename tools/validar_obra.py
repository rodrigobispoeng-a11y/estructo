"""VI.10: validação por obra real já calculada no TQS, da importação ao comparativo, sem tela.

Faz o caminho que o Eng. Rodrigo faria no programa:
1. «TQS › Importar do TQS» (`tqs.edificio_pasta.ler_pasta` + `importar`), com o fck das vigas e lajes lido dos critérios
   da raiz do edifício do TQS (CRITESC, T.10o), o dos pilares do SELEC e o das fundações da FUNDAC (para a diferença de material não virar divergência; os dois ficam no relatório);
2. Processamento global (pórtico, grelhas e vigas, pilares, fundações: `execucao_global.executar`);
3. «TQS › Comparar resultados» de todas as plantas (vigas), pilares, blocos e equilíbrio, e o aço por elemento
   (`tqs.conferencia`: detalhe do TQS × armação calculada pelo Estructo);
4. o relatório consolidado e a evolução contra a rodada anterior da mesma obra (`tqs.obra_real`).

Uso (na pasta do repositório; a pasta do TQS só é lida):
    python tools/validar_obra.py <pasta do edifício no TQS> <pasta de saída> [--rotulo OBRA-1] [--sem-aco]
       [--processos N] [--lajes-tqs lajes-As-calculado.csv]
`--lajes-tqs` (D-1884): o As/m calculado das lajes do TQS (máximo por laje, sinal e direção, CSV extraído das faixas
FAP/FAN no notebook); as plantas dele são dimensionadas no Estructo e comparadas no pico de cada laje.
Grava em <saída>: relatorio.md, relatorio.json e historico/<data-hora>.json (a evolução usa o último do histórico).
Os arquivos têm dados da obra: só no material privado, nunca no repositório (CLAUDE.md).
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

GRUPOS = ("formas", "grelhas", "portico", "vigas", "pilares", "fundacoes")
GRUPOS_VIGAS = ("formas", "grelhas", "portico", "vigas")
CRITERIO_TRES_CASAS = "grelha_cargas_tres_casas_tqs"      # D-2353/D-2354
CRITERIO_TAXA_MINIMA = "pilares_taxa_minima"               # D-3290


def _log(texto: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {texto}", flush=True)


def _fck_do_tqs(pasta) -> tuple[float | None, float | None]:
    """(fck de vigas e lajes, fck dos pilares), em MPa. T.10o: vigas e lajes pelos critérios da RAIZ do edifício
    (`tqs.criterios_pasta`, CRITESC/GRELHANL/CRESCRIT), que o TQS regrava a cada gravação do edifício; o RELGER da 1ª
    planta com resultados só na falta deles (guarda o fck do último processamento daquela planta: na OBRA-3, C30 com o
    edifício já em C40). Pilares pelo SELEC."""
    from estructo.tqs import comparar_vigas as cv
    from estructo.tqs.criterios_pasta import ler_fck
    lido = ler_fck(pasta)
    fck_v = lido.vigas_lajes
    if fck_v is None:
        for planta in cv.plantas_com_resultados(pasta):
            _e, relger, _a = cv.ler_planta(pasta, planta)
            if relger is not None and relger.fck_kgf_cm2:
                fck_v = relger.fck_kgf_cm2 / 10.0
                break
    return fck_v, lido.pilares


def _fck_adotado(lido, fck_v, edificio) -> str:
    """O fck usado e de onde veio (achado da 9ª rodada: «lido do TQS» aparecia com o padrão de 30 MPa)."""
    f = lido.fck
    origem_v = (f.origem_vigas_lajes if f and f.vigas_lajes is not None else
                "RELGER da 1ª planta" if fck_v else "padrão do Estructo, TQS sem fck em texto")
    origem_p = f.origem_pilares if f and f.pilares is not None else "igual ao de vigas e lajes"
    origem_f = f.origem_fundacoes if f and f.fundacoes is not None else "igual ao de vigas e lajes"
    plantas = [f"{p.nome} C{p.fck:g}" for p in edificio.pavimentos if p.fck is not None]
    return (f"vigas/lajes C{edificio.fck:g} ({origem_v}"
            + (f"; plantas pela listagem de vigas do TQS: {', '.join(plantas)}" if plantas else "")
            + f"), pilares C{edificio.fck_pilares:g} ({origem_p}), fundações C{edificio.fck_fundacoes:g} ({origem_f})")


def _pavimento(edificio, planta: str):
    from estructo.tqs import normalizar_nome
    alvo = normalizar_nome(planta)
    return next((p for p in edificio.pavimentos if normalizar_nome(p.nome) == alvo), None)


def comparar(pasta, edificio, r, versao: str, taxa_minima_pct: float = 0.4) -> tuple[dict, list[str], str]:
    """{área: [ComparacaoViga]}, avisos e o texto da estabilidade."""
    from estructo.tqs import comparar_cargas as cc
    from estructo.tqs import comparar_fundacoes as cf
    from estructo.tqs import comparar_pilares as cp
    from estructo.tqs import comparar_estabilidade as ce
    from estructo.tqs import comparar_vigas as cv
    from estructo.tqs import obra_real as ob
    from estructo.tqs import portico_rsx as pr
    areas: dict[str, list] = {a: [] for a in ob.AREAS}
    avisos: list[str] = []
    try:
        somas, av = cc.ler_pasta(pasta)
        avisos += av
        estab = ob.estabilidade(somas)
    except ValueError as ex:
        somas = None
        avisos.append(f"Equilíbrio: {ex}")
        estab = ob.estabilidade((), ler_ok=False)
    if r.pilares is not None and r.pilares.portico is not None:
        if somas is not None:
            areas["Equilíbrio"] = cc.comparar(somas, cc.somas_do_estructo(r.pilares.portico))
        # placar (11/12): pilares contra o caso «- VTN» do FOR*.RSX e γz dos casos simples de vento (PORALF)
        try:
            nomes = {p.id: p.nome for p in edificio.pilares}
            dims = {p.id: max((max(la.b, la.h) for la in p.lances), default=0.0) for p in edificio.pilares}
            comps, av = pr.comparar_pasta(pasta, pr.lances_xy(r.pilares.portico, nomes, dims))
            areas["Pórtico (VTN)"] = comps
            avisos += av
        except (ValueError, OSError) as ex:
            avisos.append(f"Pórtico (VTN): {ex}")
        gz_tqs = ce.ler_pasta(pasta)
        if gz_tqs:
            areas["Estabilidade"] = ce.comparar(gz_tqs, ce.gamas_do_estructo(r.pilares.portico))
    else:
        avisos.append("Equilíbrio e pilares: o pórtico do Estructo não foi resolvido")
    for planta in cv.plantas_com_resultados(pasta):
        pav = _pavimento(edificio, planta)
        proc = r.vigas.get(pav.id) if pav is not None else None
        if proc is None:
            avisos.append(f"Vigas {planta}: sem pavimento processado no Estructo"
                          + (f" ({r.erros_vigas[pav.id]})" if pav is not None and pav.id in r.erros_vigas else ""))
            continue
        esforcos, relger, av = cv.ler_planta(pasta, planta)
        tev, av_tev = cv.ler_tev_planta(pasta, planta)
        comps, mais = cv.comparar_pavimento(esforcos, proc, relger, versao_estructo=versao, tev=tev)
        for c in comps:
            c.nome = f"{planta} · {c.nome}"
        areas["Vigas"] += comps
        avisos += [f"Vigas {planta}: {a}" for a in av + av_tev + mais]
    if r.pilares is not None:
        try:
            selec, lispil, carpil, av = cp.ler_pilares(pasta)
            est = cp.lances_do_estructo(r.pilares, cotas_pisos=cp.cotas_dos_pisos(edificio))   # D-1882
            folgas = {}
            if r.pilares.portico is not None:            # D-2353: caso 1 × soma dos casos do próprio TQS
                try:
                    nomes = {p.id: p.nome for p in edificio.pilares}
                    dims = {p.id: max((max(la.b, la.h) for la in p.lances), default=0.0) for p in edificio.pilares}
                    folgas = pr.folgas_da_pasta(pasta, pr.lances_xy(r.pilares.portico, nomes, dims))
                except (ValueError, OSError) as ex:
                    avisos.append(f"Pilares: sem a folga do caso 1 × soma ({ex})")
            comps, mais = cp.comparar_edificio(selec, lispil, carpil, est, versao_estructo=versao, folgas=folgas,
                                              taxa_minima_pct=taxa_minima_pct)
            areas["Pilares"] = comps
            avisos += [f"Pilares: {a}" for a in av + mais]
        except ValueError as ex:
            avisos.append(f"Pilares: {ex}")
    if r.blocos is not None and cf.tem_resultados_de_fundacoes(pasta):
        try:   # PORLID.TXT ilegível (OBRA-1, placar 11/12) vira aviso e não derruba a rodada inteira
            blocos, cargas, av = cf.ler_fundacoes(pasta)
            comps, mais = cf.comparar_edificio(blocos, cargas, cf.blocos_do_estructo(r.blocos))
            areas["Fundações"] = comps
            avisos += [f"Fundações: {a}" for a in av + mais]
        except ValueError as ex:
            avisos.append(f"Fundações: {ex}")
    # D-1884: sapatas pelo aço necessário (As,det da DIMSAP × área requerida do Estructo); a carga no pé dos pilares
    # entra pelo N do lance 1 dos pilares
    sap_tqs = cf.ler_sapatas(pasta)
    if sap_tqs and getattr(r, "sapatas", None) is not None:
        comps, mais = cf.comparar_sapatas(sap_tqs, cf.sapatas_do_estructo(r.sapatas))
        areas["Fundações"] += comps
        avisos += [f"Sapatas: {a}" for a in mais]
    elif sap_tqs:
        avisos.append("Sapatas: a DIMSAP do TQS tem sapatas e o Estructo não processou nenhuma")
    return areas, avisos, estab


def comparar_lajes(projeto, edificio, r, csv_lajes: str) -> tuple[list, list[str]]:
    """D-1884: as plantas do CSV do TQS dimensionadas no Estructo sobre a grelha já resolvida e comparadas laje a laje
    pelo As/m calculado no pico."""
    from estructo.lajes import processamento as pl
    from estructo.tqs import comparar_lajes as cl
    linhas = cl.ler_csv(Path(csv_lajes).read_text(encoding="utf-8-sig"))
    comps, avisos = [], []
    for planta in dict.fromkeys(t.planta for t in linhas):
        pav = _pavimento(edificio, planta)
        grelha = r.vigas.get(pav.id) if pav is not None else None
        est = None
        if grelha is None:
            avisos.append(f"Lajes {planta}: sem a grelha do pavimento no Estructo")
        else:
            try:
                est = cl.lajes_do_estructo(pl.processar_pavimento(projeto, edificio, pav.id, proc=grelha))
            except Exception as erro:                # noqa: BLE001 (uma planta não derruba a rodada)
                avisos.append(f"Lajes {planta}: dimensionamento não feito ({erro})")
        comps += cl.comparar_planta(planta, [t for t in linhas if t.planta == planta], est)
    return comps, avisos


_AREAS_FOLGA_PILARES = (("Pórtico (VTN)", "Esforços verticais (VTN)"), ("Pilares", "Esforços verticais"))


def _pilares_fora(areas: dict | None) -> bool:
    """D-2427: há lance fora nos esforços verticais (pórtico VTN ou listagens de pilares), no julgamento ou na meta
    apertada do placar (D-2368)? Sem isso a folga não muda nada e a 2ª rodada dos pilares (~10× a das vigas) sobra."""
    from estructo.tqs import placar as pl
    from estructo.tqs.comparar_vigas import FORA
    if not areas:
        return False
    sub = {a: areas.get(a) or [] for a, _g in _AREAS_FOLGA_PILARES}
    if any(ln.situacao == FORA and ln.grupo == g for a, g in _AREAS_FOLGA_PILARES for c in sub[a] for ln in c.linhas):
        return True
    _p, fora, fora_ap = pl.calcular_com_apertada(sub)
    return any(f.linha.startswith(f"{g}:") for f in (*fora, *fora_ap) for _a, g in _AREAS_FOLGA_PILARES)


def folga_vigas_tres_casas(pasta_tqs, lido, fck_v, fck_p, projeto, comps_vigas, versao: str,
                           processos: int, areas: dict | None = None, aco: bool = False) -> list[str]:
    """D-2354 (Eng. Rodrigo, 16/12/2026): as vigas de novo com as cargas da grelha em 3 casas em tf/m, como o TQS grava
    o .GRE (`grelha_cargas_tres_casas_tqs`); |E(3 casas) − E| de cada linha de esforço e reação vira folga
    (`comparar_vigas.com_folga_da_variante`). Edifício importado de novo (mesmos ids), critérios da rodada + o das 3
    casas; só os passos das vigas e, com `areas` (D-2427), os dos pilares, para a mesma folga nos esforços dos lances
    («Pórtico (VTN)» e «Pilares»). `aco` (D-2493, aguarda validação): a folga também nas linhas de aço do RELGER."""
    from estructo import execucao_global as eg
    from estructo.modelo import Criterio, Obra, Projeto
    from estructo.tqs import comparar_vigas as cv
    from estructo.tqs import edificio_pasta as ep
    edificio, _av = ep.importar(lido, fck_v or 25.0, semente_ids=f"VI.10:{Path(pasta_tqs).name}",
                                fck_vigas_por_planta=True)
    if fck_p:
        edificio.fck_pilares = fck_p
    crits = [c for c in projeto.criterios if c.chave != CRITERIO_TRES_CASAS]   # mesmos ids: mesma semente
    proj = Projeto(obra=Obra("folga 3 casas", autores=["Eng. Rodrigo"]), edificios=[edificio],
                   criterios=[*crits, Criterio(CRITERIO_TRES_CASAS, True, "edifício", edificio.id)])
    # D-2427: também os pilares, para a folga dos esforços dos lances (pórtico VTN e listagens de pilares), só se
    # algum lance estiver fora: a folga só muda a situação de linha fora, e os pilares custam ~10× o tempo das vigas
    areas = areas if _pilares_fora(areas) else None
    r = eg.executar(proj, edificio, (*GRUPOS_VIGAS, "pilares") if areas else GRUPOS_VIGAS, processos=processos)
    variante = []
    for planta in cv.plantas_com_resultados(pasta_tqs):
        pav = _pavimento(edificio, planta)
        proc = r.vigas.get(pav.id) if pav is not None else None
        if proc is None:
            continue
        esforcos, relger, _a = cv.ler_planta(pasta_tqs, planta)
        tev, _b = cv.ler_tev_planta(pasta_tqs, planta)
        comps, _c = cv.comparar_pavimento(esforcos, proc, relger, versao_estructo=versao, tev=tev)
        for c in comps:
            c.nome = f"{planta} · {c.nome}"
        variante += comps
    grupos = cv.GRUPOS_FOLGA_VARIANTE_ACO if aco else cv.GRUPOS_FOLGA_VARIANTE
    n = cv.com_folga_da_variante(comps_vigas, variante, "do .GRE com 3 casas", grupos)
    saida = [f"Vigas: folga do .GRE com 3 casas em {n} linhas (D-2354" + (", aço D-2493)" if aco else ")")]
    if areas and getattr(r, "pilares", None) is not None:
        # D-2427 (VI.11c2s, geometria especial, P6 lances 2 e 4 e P8 lance 3): o momento do eixo menor dos pilares
        # internos é a sobra de dois vãos quase iguais; o .GRE em 3 casas (L1 0,0267 → 0,027 tf/m, L3 0,0259 → 0,026)
        # desequilibra os vãos e mexe 0,1 kN·m nele. A mesma folga das vigas (D-2354), linha a linha
        outra, _av, _e = comparar(pasta_tqs, edificio, r, versao)
        for area, grupo in _AREAS_FOLGA_PILARES:
            if areas.get(area) and outra.get(area):
                k = cv.com_folga_da_variante(areas[area], outra[area], "do .GRE com 3 casas", (grupo,))
                saida.append(f"{area}: folga do .GRE com 3 casas em {k} linhas (D-2427)")
    return saida


def criterio_tipado(chave: str, valor: float):
    """O 1/0 da linha de comando no tipo do critério: como número, a sobrescrita de «sim/não» (VI.11b) e de «escolha»
    (D-2599) era ignorada em silêncio."""
    from estructo import criterios as cr
    d = cr.POR_CHAVE.get(chave)
    if d is None:
        raise SystemExit(f"critério desconhecido: {chave}")
    if d.tipo == "escolha":
        if set(d.opcoes) != {"Sim", "Não"}:
            raise SystemExit(f"{chave}: critério de escolha, sem valor numérico ({', '.join(d.opcoes)})")
        return "Sim" if valor else "Não"
    return bool(valor) if d.tipo == "sim/não" else valor


def validar(pasta_tqs: str, saida: str, rotulo: str = "", aco: bool = True, processos: int = 0,
            lajes_tqs: str = "", criterios_extra: dict[str, float] | None = None,
            folga_tres_casas: bool = True, folga_tres_casas_aco: bool = True) -> dict:
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])

    from estructo import execucao_global as eg
    from estructo.modelo import Obra, Projeto
    from estructo.tqs import conferencia as cfr
    from estructo.tqs import edificio_pasta as ep
    from estructo.tqs import obra_real as ob
    from estructo.tqs.importar_rpus import criterios_sem_hiperestatico

    destino = Path(saida)
    (destino / "historico").mkdir(parents=True, exist_ok=True)
    tempos: dict[str, float] = {}
    from estructo.versao import atual
    v = atual()
    # clone raso conta "0.1.?": o hash do commit identifica a rodada (achado C11 da 7ª rodada)
    versao = f"{v.numero} ({v.commit})" if v.commit and v.commit not in v.numero else v.numero

    _log(f"importando {pasta_tqs}")
    t = time.perf_counter()
    fck_v, fck_p = _fck_do_tqs(pasta_tqs)
    lido = ep.ler_pasta(pasta_tqs)
    # VI.10b5 (C9): ids reproduzíveis, para a mesma obra dar o mesmo edifício em todas as rodadas
    edificio, avisos_imp = ep.importar(lido, fck_v or 25.0, semente_ids=f"VI.10:{Path(pasta_tqs).name}",
                                       fck_vigas_por_planta=True)   # T.10o2: igual com igual, planta a planta
    if fck_p:
        edificio.fck_pilares = fck_p
    tempos["importar"] = time.perf_counter() - t
    # C3 (D-1660): a ligação viga–pilar com os critérios do pórtico e da grelha do TQS (CRITPOR/CRITGRE)
    sem_hiper = criterios_sem_hiperestatico(lido, edificio)
    projeto = Projeto(obra=Obra(f"VI.10: {rotulo or edificio.nome}", autores=["Eng. Rodrigo"]), edificios=[edificio],
                      criterios=[*ep.criterios_do_tqs(lido, edificio), *sem_hiper])
    # D-3290: os pilares com a taxa mínima com que o TQS dimensionou esta obra (0,5 % nas obras do escritório). Só aqui, na
    # comparação: a importação no programa fica com o padrão de 0,4 % da norma (decisão do Eng. Rodrigo de 11/12/2026)
    from estructo.modelo import Criterio
    from estructo.tqs import comparar_pilares as cp
    taxa_min, avisos_taxa = cp.taxa_minima_da_obra(pasta_tqs)
    if taxa_min is not None:
        projeto.criterios.append(Criterio(CRITERIO_TAXA_MINIMA, taxa_min, "edifício", edificio.id, "TQS: PILAR/LISPIL.LST"))
    if criterios_extra:
        # obra-padrão (13/12/2026): critérios ligados na rodada enquanto a troca de padrão não mescla (thread
        # «Alinhar os padrões de cálculo às escolhas do TQS»); ficam no relatório
        nomes = set(criterios_extra)
        projeto.criterios = [c for c in projeto.criterios if c.chave not in nomes]
        projeto.criterios += [Criterio(k, criterio_tipado(k, v), "edifício", edificio.id) for k, v in criterios_extra.items()]
        _log("critérios da rodada: " + ", ".join(f"{k}={v:g}" for k, v in criterios_extra.items()))

    taxa_usada = next((float(c.valor) for c in projeto.criterios if c.chave == CRITERIO_TAXA_MINIMA), 0.4)
    _log("processamento global")
    t = time.perf_counter()
    n = processos or eg.processos_disponiveis()
    r = eg.executar(projeto, edificio, GRUPOS, aviso=lambda a: a.estado != "rodando" and _log(f"  {a.passo}: {a.texto}"),
                    processos=n)
    tempos["processar"] = time.perf_counter() - t

    _log("comparando")
    t = time.perf_counter()
    areas, avisos, estab = comparar(pasta_tqs, edificio, r, versao, taxa_usada)
    avisos += [f"Pilares: {a}" for a in avisos_taxa]
    tempos["comparar"] = time.perf_counter() - t
    if folga_tres_casas and not any(c.chave == CRITERIO_TRES_CASAS and c.valor for c in projeto.criterios):
        _log("vigas e pilares com o .GRE em 3 casas, para a folga (D-2354, D-2427)")
        t = time.perf_counter()
        avisos += folga_vigas_tres_casas(pasta_tqs, lido, fck_v, fck_p, projeto, areas["Vigas"], versao, n, areas,
                                         folga_tres_casas_aco)
        tempos["folga 3 casas"] = time.perf_counter() - t
    t = time.perf_counter()
    if lajes_tqs:
        _log("lajes (As/m calculado no pico, D-1884)")
        areas["Lajes"], av = comparar_lajes(projeto, edificio, r, lajes_tqs)
        avisos += av
    tempos["comparar"] += time.perf_counter() - t
    if aco:
        _log("aço por elemento (detalhe do TQS × armação do Estructo)")
        t = time.perf_counter()
        confs, av = cfr.conferir(projeto, edificio, pilares=r.pilares, sapatas=r.sapatas, blocos=r.blocos)
        areas["Aço por elemento"] = ob.comparacoes_do_aco(confs)
        avisos += [f"Aço: {a}" for a in av]
        tempos["aco"] = time.perf_counter() - t

    erros = [f"Processamento {k}: {v}" for k, v in r.erros.items()]
    erros += [f"Grelha {k}: {v}" for k, v in r.erros_vigas.items()]
    medidas = {"Máquina": f"{platform.node()} ({os.cpu_count()} processadores lógicos, {n} processos)",
               "fck adotado": _fck_adotado(lido, fck_v, edificio),
               "Taxa mínima dos pilares": (f"{taxa_usada:g} %".replace(".", ",")
                                           + (" (da rodada)" if CRITERIO_TAXA_MINIMA in (criterios_extra or {}) else
                                              " (LISPIL do TQS)" if taxa_min is not None else " (padrão do Estructo)")),
               **({"Hiperestático das RPUs": "fora da comparação, o TQS não o calculou nesta obra (D-2599)"}
                  if any(c in projeto.criterios for c in sem_hiper) else {}),
               "Tempos": ", ".join(f"{k} {v:.0f} s" for k, v in tempos.items())}
    rel = ob.consolidar(rotulo or edificio.nome, areas, estab, [*erros, *avisos, *(f"Importação: {a}" for a in
                                                                                  avisos_imp)],
                        versao, time.strftime("%d/%m/%Y %H:%M"), medidas)
    historico = sorted((destino / "historico").glob("*.json"))
    evol = ob.evolucao(json.loads(historico[-1].read_text(encoding="utf-8")), rel) if historico else None
    texto = ob.relatorio_md(rel, evol)
    (destino / "relatorio.md").write_text(texto, encoding="utf-8")
    (destino / "relatorio.json").write_text(ob.para_json(rel), encoding="utf-8")
    (destino / "historico" / f"{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(ob.para_json(rel), encoding="utf-8")
    _log(f"gravado em {destino}: {rel.dentro} dentro, {rel.fora} fora")
    return {"dentro": rel.dentro, "fora": rel.fora, "tempos": tempos,
            "resumo": [(g.area, g.grupo, g.dentro, g.fora) for g in rel.resumo]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pasta_tqs")
    ap.add_argument("saida")
    ap.add_argument("--rotulo", default="")
    ap.add_argument("--sem-aco", action="store_true")
    ap.add_argument("--processos", type=int, default=0)
    ap.add_argument("--lajes-tqs", default="")
    ap.add_argument("--criterio", action="append", default=[], metavar="NOME=VALOR",
                    help="critério do edifício nesta rodada (repetível; sim/não como 1/0)")
    ap.add_argument("--sem-folga-tres-casas", action="store_true",
                    help="sem a 2ª rodada das vigas com o .GRE em 3 casas (folga da D-2354)")
    ap.add_argument("--sem-folga-tres-casas-aco", action="store_true",
                    help="a folga das 3 casas só nos esforços e reações, sem o aço do RELGER (padrão desde a D-2493, "
                         "Eng. Rodrigo 22/12/2026: também na flexão e no cisalhamento)")
    a = ap.parse_args(argv)
    extra = {k.strip(): float(v) for k, v in (c.split("=", 1) for c in a.criterio)}
    n = validar(a.pasta_tqs, a.saida, a.rotulo, not a.sem_aco, a.processos, a.lajes_tqs, extra,
                not a.sem_folga_tres_casas, not a.sem_folga_tres_casas_aco)
    print(json.dumps(n, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
