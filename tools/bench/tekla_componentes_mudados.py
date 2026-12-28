"""TK.5c no Tekla de verdade: põe um componente no modelo de teste aberto (EST-...), importa, muda uma medida dele e move os parafusos, e passa cada
leitura pelo «Atualizar pelo Tekla». Diz se os GUIDs das peças do componente ficam. Não salva o modelo e só tira o que pôs.

    python tools/bench/tekla_componentes_mudados.py SAIDA.json
"""
import json
import sys
from pathlib import Path

import tekla_componentes as tc

from estructo.modelo import comandos as cmd
from estructo.tekla import ponte_windows as ponte
from estructo.tekla.atualizar import planejar
from estructo.tekla.casar import casar
from estructo.tekla.enviar import edificio_para_tekla
from estructo.tekla.receber import tekla_para_edificio

LISTAS = ("pecas", "parafusos", "soldas")
# (número, nome, caso, atributo da espessura da chapa, para onde os parafusos vão em mm)
CASOS = ((144, "End plate", "na alma", "tpl1", (0.0, 0.0, -10.0)), (146, "Shear plate simple", "na alma", "tpl1", (5.0, 0.0, 0.0)),
         (1042, "Base plate", "base", "tpl1", None))


def so_o_meu(lido, antes):
    """A leitura sem o que já estava no modelo."""
    return {**lido, "malhas": [], **{k: [p for p in lido[k] if p["guid"] not in antes[k]] for k in LISTAS}}


def main():
    saida = Path(sys.argv[1])
    lido = ponte.ler()
    if not str(lido["tekla"].get("modelo", "")).startswith("EST-"):
        sys.exit("abra um modelo de teste (EST-...)")
    antes = {k: {p["guid"] for p in lido[k]} for k in LISTAS}
    pasta = ponte.pasta_do_tekla()
    exe, tudo = tc.programa(pasta), []
    try:
        e = tc.edificio()
        envio = edificio_para_tekla(e, ponte.catalogo())
        envio.pop("malha")
        ponte.gravar(casar(envio, edificio_para_tekla(e), lido))
        base = ponte.ler()
        for numero, nome, caso, atributo, desloca in CASOS:
            principal, outras, ponto = tc.ligadas(tc.minhas(base), caso)
            posto = tc.chamar(exe, pasta, "por", {"numero": numero, "nome": nome, "detalhe": ponto is not None, "principal": principal, "secundarias": outras,
                                                  "ponto": ponto})
            leitura = so_o_meu(ponte.ler(), antes)
            tudo.append({"numero": numero, "passo": "posto", "leitura": leitura})
            aqui, _avisos = tekla_para_edificio(leitura)
            print(numero, nome, posto, [(x.nome, x.tipo) for x in aqui.ligacoes_metalicas], flush=True)

            def passo(titulo, comando, entrada, aqui=aqui, numero=numero):
                eram = {p["guid"] for k in LISTAS for p in tudo[-1]["leitura"][k] if p.get("componente")}
                r = tc.chamar(exe, pasta, comando, entrada)
                agora = so_o_meu(ponte.ler(), antes)
                tudo.append({"numero": numero, "passo": titulo, "resposta": r, "leitura": agora})
                sao = {p["guid"] for k in LISTAS for p in agora[k] if p.get("componente")}
                plano = planejar(aqui, agora)
                cmd.aplicar(aqui, plano.diferenca)
                aqui.ponte_tekla = plano.registro()
                print("  ", titulo, r, f"GUIDs que ficaram: {len(eram & sao)} de {len(eram)}", *plano.linhas, sep="\n      ")
                print("      de novo:", "nada" if planejar(aqui, agora).diferenca.vazia else "MUDA", flush=True)
            passo("espessura 32", "mudar", {"guid": posto["guid"], "atributo": atributo, "valor": 32.0})
            grupo = next((b for b in tudo[-1]["leitura"]["parafusos"] if (b.get("componente") or {}).get("guid") == posto["guid"]), None)
            if desloca and grupo:
                passo(f"parafusos {desloca}", "mover", {"guid": grupo["guid"], "desloca": desloca})
            tc.chamar(exe, pasta, "tirar", posto["guid"], com_saida=False)
    finally:
        saida.write_text(json.dumps(tudo, ensure_ascii=False), encoding="utf-8")
        lido = ponte.ler()
        ficam = [q["id"] for q in lido["pecas"] if q["id"] and not q["id"].startswith(tc.MEU)]
        presas = [q["id"] for k in ("parafusos", "soldas") for q in lido[k] if q["id"]]
        r = ponte.gravar({"formato": "estructo-tekla", "versao": 1, "pecas": [], "manter": ficam, "ligacoes": presas, "apagar_sobras": True})
        depois = ponte.ler()
        print("tiradas:", r["apagadas"], "o resto do modelo igual:", {k: {p["guid"] for p in depois[k]} == v for k, v in antes.items()})


if __name__ == "__main__":
    main()
