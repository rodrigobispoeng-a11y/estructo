"""TK.5d no Tekla de verdade, no modelo de teste aberto (EST-...): põe um componente de cada vez, muda a ligação pelo Estructo e a envia, confere o que
o componente virou, e depois o apaga e vê o que o «Atualizar pelo Tekla» oferece. Antes, muda um atributo por vez e anota o que cada um move, para
conferir a tabela de `enviar_componentes`. Não salva o modelo e só tira o que pôs.

    python tools/bench/tekla_componentes_daqui.py SAIDA.json [--sem-sondar]
"""
import copy
import json
import sys
import time
import traceback
from pathlib import Path

import tekla_componentes as tc
from tekla_componentes_mudados import LISTAS, so_o_meu

from estructo.modelo import comandos as cmd
from estructo.modelo import ligacoes_modelo as lm
from estructo.tekla import enviar_componentes as ec
from estructo.tekla import ponte_windows as ponte
from estructo.tekla.atualizar import planejar
from estructo.tekla.casar import casar
from estructo.tekla.enviar import edificio_para_tekla
from estructo.tekla.receber import tekla_para_edificio

SOLDAS = [{f"w{n}_size": 11.0} for n in range(1, 7)]
DE_CIMA = {"lbtyp": 1}
CASOS = (
    (144, "End plate", "na alma", ({"espessura": 32.0}, {"linhas": 3, "passos": "80; 100", "borda": 40.0, "sobra_cima": 0.0, "sobra_baixo": 10.0},
                                   {"largura": 190.0, "gabarito": 110.0}, {"diametro": '7/8"'}, {"aco": "ASTM A572 Gr. 50"}),
     ({"tpl1": 32.0}, {"nb": 3, "lbd": "80 100"}, {"rb1": 61.0}, {"rb2": 62.0}, {**DE_CIMA, "lba": 63.0}, {**DE_CIMA, "lba": -20.0}, {"nw": 2, "lwd": "111"},
      {"rw1": 64.0}, {"rw2": 65.0}, {"lwtyp": 2, "lwa": 7.0}, {"hpl1": 400.0}, {"bpl1": 210.0}, *SOLDAS)),
    (146, "Shear plate simple", "na alma", ({"espessura": 16.0}, {"linhas": 2, "passos": "90", "borda": 45.0, "altura": 180.0, "do_topo": 60.0},
                                            {"borda_h": 45.0}),
     ({"tpl1": 16.0}, {"nb": 2, "lbd": "91"}, {"rb1": 41.0}, {"rb2": 42.0}, {**DE_CIMA, "lba": 103.0}, {"lwa": 54.0}, {"lwtyp": 1, "lwa": 54.0}, {"rw1": 55.0},
      {"rw2": 56.0}, {"hpl1": 190.0}, {"bpl1": 140.0}, *SOLDAS)),
    (1042, "Base plate", "base", ({"espessura": 32.0}, {"largura": 460.0, "comprimento": 500.0}, {"passo_x": 330.0, "passo_y": 370.0}),
     ({"tpl1": 32.0}, {"hpl1": 510.0}, {"bpl1": 470.0}, {"nw": 2, "lwd": "331"}, {"nb": 2, "lbd": "371"}, {"rb1": 57.0}, {"rw1": 58.0}, *SOLDAS)),
    (1003, "Stiffeners", "enrijecedor", ({"espessura": 16.0},), ({"tpl1": 16.0}, {"tpl2": 16.0}, {"tpl3": 16.0}, {"tpl4": 16.0}, *SOLDAS)),
    (77, "Splice connection", "emenda", ({"t_alma": 16.0},), (*({f"tpl{n}": 17.0} for n in range(1, 7)), {"nb": 3, "lbd": "77 77"}, {"nw": 2, "lwd": "78"})),
)


class DoTeste:
    """A ponte, sem o que já estava no modelo."""

    def __init__(self, antes):
        self.antes, self.componentes = antes, ponte.componentes

    def ler(self):
        return so_o_meu(ponte.ler(), self.antes)


def medidas(lido, guid) -> dict:
    """O que o componente tem agora: as chapas, os parafusos e as soldas."""
    dele = {k: [d for d in lido[k] if (d.get("componente") or {}).get("guid") == guid] for k in LISTAS}
    r = {}
    for k, p in enumerate(dele["pecas"], start=1):
        r[f"chapa {k}"] = [p["perfil"], p["material"], [round(x, 1) for x in (*p["minimo"], *p["maximo"])]]
    for k, b in enumerate(dele["parafusos"], start=1):
        r[f"parafusos {k}"] = [b["diametro"], b["norma"], sorted([round(x, 1) for x in q] for q in b["pontos"])]
    for k, s in enumerate(dele["soldas"], start=1):
        r[f"solda {k}"] = [s["perna"], s["perna_embaixo"], s["contorno"]]
    return r


def sondar(do_teste, guid, sondas, passos) -> None:
    era = medidas(do_teste.ler(), guid)
    print("  como o padrão do Tekla o faz:", era, flush=True)
    for atributos in sondas:
        r = do_teste.componentes({"componentes": [{"guid": guid, "atributos": ec.em_lista(atributos)}]})["componentes"][0]
        ficou = medidas(do_teste.ler(), guid)
        mudou = {k: (era.get(k), ficou.get(k)) for k in sorted({*era, *ficou}) if era.get(k) != ficou.get(k)}
        passos.append({"sonda": atributos, "resposta": r, "mudou": mudou})
        print("  sonda", atributos, "antes", [a["valor"] for a in r.get("antes", ())], r.get("erro") or r.get("mudou"), "→", mudou or "nada", flush=True)
        do_teste.componentes({"componentes": [{"guid": guid, "atributos": r.get("antes") or []}]})
    volta = medidas(do_teste.ler(), guid)
    print("  depois das sondas:", "como era" if volta == era else f"DIFERENTE {volta}", flush=True)


def pelo_estructo(do_teste, aqui, mudancas, catalogo, passos) -> None:
    for valores in mudancas:
        e = copy.deepcopy(aqui)                                            # a mudança que não foi não atrapalha a seguinte
        x = copy.deepcopy(e.ligacoes_metalicas[0])
        x.parametros.update(valores)
        try:
            cmd.aplicar(e, lm.lancar(e, x))
        except cmd.ComandoRecusado as erro:
            print("  aqui não se faz:", valores, erro, flush=True)
            continue
        x, dela = e.ligacoes_metalicas[0], set(e.ligacoes_metalicas[0].criadas.values())
        sem_catalogo, lido, feito = edificio_para_tekla(e), do_teste.ler(), {}
        c = ec.preparar(e, edificio_para_tekla(e, catalogo), sem_catalogo, lido, catalogo)
        dobradas = [d["id"] for k in LISTAS for d in c.dados.get(k, ()) if d["id"].split(":")[0] in dela]
        e.ponte_tekla = c.concluir(do_teste, e.ponte_tekla, feito)
        plano = planejar(e, do_teste.ler(), catalogo)
        certo = feito.get("componentes") == 1 and plano.diferenca.vazia and not dobradas
        passos.append({"mudança": valores, "atributos": [m.atributos for m in c.mudancas], "avisos": [*c.avisos, *feito.get("avisos", ())], "certo": certo,
                       "linhas": plano.linhas})
        print("  mudança", valores, "CERTA" if certo else "NÃO FOI", passos[-1]["atributos"], passos[-1]["avisos"], "" if certo else plano.linhas, flush=True)
        if feito.get("componentes"):
            aqui = e


def main():
    saida = Path(sys.argv[1])
    lido = ponte.ler()
    if not str(lido["tekla"].get("modelo", "")).startswith("EST-"):
        sys.exit("abra um modelo de teste (EST-...)")
    antes = {k: {p["guid"] for p in lido[k]} for k in LISTAS}
    pasta = ponte.pasta_do_tekla()
    exe, tudo, catalogo, do_teste = tc.programa(pasta), [], ponte.catalogo(), DoTeste(antes)
    try:
        e = tc.edificio()
        envio = edificio_para_tekla(e, catalogo)
        envio.pop("malha")
        ponte.gravar(casar(envio, edificio_para_tekla(e), lido))
        base = ponte.ler()
        for numero, nome, caso, mudancas, sondas in CASOS:
            inicio, passos = time.perf_counter(), []
            tudo.append({"numero": numero, "caso": caso, "passos": passos})
            principal, outras, ponto = tc.ligadas(tc.minhas(base), caso)
            posto = tc.chamar(exe, pasta, "por", {"numero": numero, "nome": nome, "detalhe": ponto is not None, "principal": principal, "secundarias": outras,
                                                  "ponto": ponto})
            print(numero, nome, posto, flush=True)
            leitura = do_teste.ler()
            tudo[-1]["leitura"] = leitura
            aqui, avisos = tekla_para_edificio(leitura)
            print("  aqui:", [(x.nome, x.tipo, x.parametros) for x in aqui.ligacoes_metalicas] or avisos, flush=True)
            etapas = [] if "--sem-sondar" in sys.argv else [lambda g=posto["guid"], q=sondas, p=passos: sondar(do_teste, g, q, p)]
            if aqui.ligacoes_metalicas:
                etapas.append(lambda e=aqui, q=mudancas, p=passos: pelo_estructo(do_teste, e, q, catalogo, p))
            for etapa in etapas:
                try:
                    etapa()
                except Exception:                                          # a rodada no Tekla é uma só: o resto segue
                    passos.append({"parou": traceback.format_exc()})
                    print("  parou:", passos[-1]["parou"], flush=True)
            tc.chamar(exe, pasta, "tirar", posto["guid"], com_saida=False)
            if aqui.ligacoes_metalicas:
                plano = planejar(aqui, do_teste.ler(), catalogo)
                passos.append({"apagado": plano.linhas})
                print("  apagado no Tekla:", [q for q in plano.linhas if q[0] != "Resultado"], f"{time.perf_counter() - inicio:.0f} s", flush=True)
    finally:
        saida.write_text(json.dumps(tudo, ensure_ascii=False, default=str), encoding="utf-8")
        lido = ponte.ler()
        ficam = [q["id"] for q in lido["pecas"] if q["id"] and not q["id"].startswith(tc.MEU)]
        presas = [q["id"] for k in ("parafusos", "soldas") for q in lido[k] if q["id"]]
        r = ponte.gravar({"formato": "estructo-tekla", "versao": 1, "pecas": [], "manter": ficam, "ligacoes": presas, "apagar_sobras": True})
        depois = ponte.ler()
        print("tiradas:", r["apagadas"], "o resto do modelo igual:", {k: {p["guid"] for p in depois[k]} == v for k, v in antes.items()})


if __name__ == "__main__":
    main()
