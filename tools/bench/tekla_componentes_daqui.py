"""TK.5d no Tekla de verdade, no modelo de teste aberto (EST-...): põe um componente de cada vez, muda a ligação pelo Estructo e a envia, confere o que
o componente virou, e depois o apaga e vê o que o «Atualizar pelo Tekla» oferece. Antes, muda um atributo por vez e anota o que cada um move, para
conferir a tabela de `enviar_componentes`. Não salva o modelo e só tira o que pôs.

    python tools/bench/tekla_componentes_daqui.py SAIDA.json [--sem-sondar] [--segunda | --terceira | --quarta]

`--segunda` (TK.5e): a perna da solda, as talas das mesas, a viga inclinada, a viga em viga com recorte (TK.5f) e a numeração das soldas dos componentes que faltam.
`--terceira` (TK.5g e TK.5h): a chapa simples na viga que sobe e na que desce, com duas colunas, a viga soldada de penetração e o atributo do tipo da solda.
`--quarta` (TK.5i): a segunda coluna na chapa inclinada e o tipo da solda, mandados pelo Estructo.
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
from estructo.modelo.barras_metalicas import BarraMetalica
from estructo.modelo.pecas_soldadas import FILETE, TOTAL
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

TODAS_AS_SOLDAS = [{f"w{n}_size": 11.0} for n in range(1, 11)]
PERNA = ({"perna": 9.0},)
LINHAS_INCLINADAS = {144: {"linhas": 3, "passos": "80; 90", "borda": 40.0}, 146: {"linhas": 2, "passos": "90", "borda": 45.0, "altura": 180.0, "do_topo": 60.0}}
SEGUNDA = (
    *((n, nome, caso, PERNA, ()) for n, nome, caso in ((144, "End plate", "na alma"), (144, "End plate", "na mesa"), (146, "Shear plate simple", "na alma"),
                                                       (1042, "Base plate", "base"), (1003, "Stiffeners", "enrijecedor"))),
    *((n, nome, "inclinada", (LINHAS_INCLINADAS[n],), ({**DE_CIMA, "lba": 100.0},)) for n, nome in ((144, "End plate"), (146, "Shear plate simple"))),
    # TK.5f: a viga que chega a outra viga, com as mesas recortadas
    *((n, nome, "viga em viga", ({"espessura": 16.0}, *PERNA), ()) for n, nome in ((144, "End plate"), (29, "End plate"), (146, "Shear plate simple"))),
    (77, "Splice connection", "emenda", ({"t_alma": 16.0}, {"t_mesa": 16.0}), tuple({f"tpl{n}": 17.0} for n in (2, 3, 6, 7, 8, 9, 10))),
    *((n, nome, caso, (), TODAS_AS_SOLDAS) for n, nome, caso in (
        (128, "Welded column with stiffeners", "na mesa"), (31, "Welded column", "na mesa"), (29, "End plate", "na alma"), (101, "End plate", "na alma"),
        (103, "Shear plate", "na alma"), (35, "Shear plate simple", "na alma"), (1004, "Base plate", "base"))),
)

# os nomes `w1_type` e `w1_type2` são palpite pelo `w1_size`: a sonda diz se valem
TIPO_DA_SOLDA = ({"w1_type": 4}, {"w1_type2": 4}, {"w1_type": 10}, {"w5_type": 4})
TERCEIRA = (
    *((146, "Shear plate simple", caso, (LINHAS_INCLINADAS[146], {"borda_h": 45.0}), ({**DE_CIMA, "lba": 100.0}, {"nw": 2, "lwd": "80"}, {"nb": 2, "lbd": "90"}))
      for caso in ("inclinada", "inclinada para baixo")),
    (128, "Welded column with stiffeners", "na mesa", (), ()),
    (144, "End plate", "na alma", (), TIPO_DA_SOLDA), (146, "Shear plate simple", "na alma", (), TIPO_DA_SOLDA),
)
DUAS_COLUNAS = {"colunas": 2, "passo_colunas": 70.0, "largura": 150.0, "linhas": 2, "passos": "80", "altura": None, "do_topo": None}
QUARTA = (
    *((146, "Shear plate simple", caso, (DUAS_COLUNAS,), ()) for caso in ("inclinada", "inclinada para baixo")),
    *((n, nome, caso, ({"solda": TOTAL}, {"solda": FILETE, "perna": 8.0}), ({f"w{k}_type": 4, f"w{k}_type2": 4, f"w{k}_size": 0.0, f"w{k}_size2": 0.0},))
      for n, nome, caso, k in ((144, "End plate", "na alma", 1), (146, "Shear plate simple", "na alma", 5), (1042, "Base plate", "base", 1))),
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
    nome = {p["guid"]: f"chapa {k}" for k, p in enumerate(dele["pecas"], start=1)}
    for k, s in enumerate(dele["soldas"], start=1):
        r[f"solda {k}"] = [s.get("tipo"), s.get("tipo_embaixo"), s["perna"], s["perna_embaixo"], s["contorno"], [nome.get(s[q], "perfil") for q in ("principal", "secundaria")]]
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


def talas_das_mesas(passos) -> None:
    """Põe na tabela, só nesta rodada, os atributos que a sonda viu mudar a espessura das chapas da emenda sem criar outras."""
    achados = [next(iter(p["sonda"])) for p in passos if "sonda" in p and p["mudou"] and all(
        k.startswith("chapa") and a and b for k, (a, b) in p["mudou"].items()) and any("17" in b[0] and "17" not in a[0] for a, b in p["mudou"].values())]
    print("  talas das mesas:", achados, flush=True)
    ec.GRUPOS[lm.TALAS] = (*ec.GRUPOS[lm.TALAS], (("t_mesa",), lambda v, _c: {n: float(v["t_mesa"]) for n in achados}))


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
        e, casos = tc.edificio(), QUARTA if "--quarta" in sys.argv else TERCEIRA if "--terceira" in sys.argv else SEGUNDA if "--segunda" in sys.argv else CASOS
        x = tc.X0 + 6
        e.barras_metalicas.append(BarraMetalica("I1", id=tc.MEU + "I1", inicio=(x, 0.0, 1.0), fim=(x + 3, 0.0, 2.0), perfil="W 310 × 38,7"))
        e.barras_metalicas.append(BarraMetalica("I2", id=tc.MEU + "I2", inicio=(x, 0.0, 1.6), fim=(x - 3, 0.0, 0.6), perfil="W 310 × 38,7"))
        envio = edificio_para_tekla(e, catalogo)
        envio.pop("malha")
        ponte.gravar(casar(envio, edificio_para_tekla(e), lido))
        base = ponte.ler()
        for numero, nome, caso, mudancas, sondas in casos:
            inicio, passos = time.perf_counter(), []
            tudo.append({"numero": numero, "caso": caso, "passos": passos})
            if caso.startswith("inclinada"):
                viga = "I1" if caso == "inclinada" else "I2"
                de = {q: next(p["guid"] for p in tc.minhas(base).values() if p["id"].startswith(f"{tc.MEU}{q}:")) for q in ("P2", viga)}
                principal, outras, ponto = de["P2"], [de[viga]], None
            else:
                principal, outras, ponto = tc.ligadas(tc.minhas(base), caso)
            posto = tc.chamar(exe, pasta, "por", {"numero": numero, "nome": nome, "detalhe": ponto is not None, "principal": principal, "secundarias": outras,
                                                  "ponto": ponto})
            print(numero, nome, posto, flush=True)
            leitura = do_teste.ler()
            tudo[-1]["leitura"] = leitura
            if caso == "viga em viga":
                print("  cortes da viga:", [q.get("cortes") for q in leitura["pecas"] if q["guid"] in outras], flush=True)
            aqui, avisos = tekla_para_edificio(leitura)
            print("  aqui:", [(x.nome, x.tipo, x.parametros) for x in aqui.ligacoes_metalicas] or avisos, flush=True)
            etapas = [] if "--sem-sondar" in sys.argv else [lambda g=posto["guid"], q=sondas, p=passos: sondar(do_teste, g, q, p)]
            if numero == 77 and "--segunda" in sys.argv:
                etapas.append(lambda p=passos: talas_das_mesas(p))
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
