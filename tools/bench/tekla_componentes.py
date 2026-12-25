"""TK.5b no Tekla de verdade: põe no modelo de teste aberto (EST-...) um componente de ligação do Tekla de cada vez, lê o que ele fez e o tira.
A leitura fica num arquivo, com as peças ligadas, as chapas, os parafusos e as soldas de cada caso. Não salva o modelo e só tira o que pôs.

    python tools/bench/tekla_componentes.py SAIDA.json [--so 144,1042]
"""
import json
import math
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).parents[2]
sys.path[:0] = [str(RAIZ)]

from estructo.modelo import Edificio, Pavimento                          # noqa: E402
from estructo.modelo import barras_metalicas as bm                       # noqa: E402
from estructo.modelo import elementos as el                              # noqa: E402
from estructo.modelo.pre_moldado import METALICA                         # noqa: E402
from estructo.tekla import ponte_windows as ponte                        # noqa: E402
from estructo.tekla.casar import casar                                   # noqa: E402
from estructo.tekla.componentes import COMPONENTES                       # noqa: E402
from estructo.tekla.enviar import edificio_para_tekla                    # noqa: E402

MEU, X0 = "CMP-", 160.0
# (número, nome, caso)
CASOS = [
    *((n, nome, caso) for n, nome in ((29, "End plate"), (101, "End plate"), (144, "End plate"), (34, "Shear plate"), (35, "Shear plate simple"), (103, "Shear plate"),
                                      (146, "Shear plate simple"), (31, "Welded column"), (128, "Welded column with stiffeners")) for caso in ("na alma", "na mesa")),
    *((n, nome, "viga em viga") for n, nome in ((29, "End plate"), (144, "End plate"), (34, "Shear plate"), (35, "Shear plate simple"), (103, "Shear plate"),
                                                (146, "Shear plate simple"))),
    (32, "Simple end plate", "na mesa"),
    (14, "Joining plates", "emenda"), (77, "Splice connection", "emenda"),
    (55, "Simple base plate", "base"), (1004, "Base plate", "base"), (1031, "Simple base plate 2", "base"), (1042, "Base plate", "base"),
    (1003, "Stiffeners", "enrijecedor"), (1017, "Horizontal stiffener", "enrijecedor"), (1030, "Column stiffeners", "enrijecedor no pilar"), (1041, "Stiffeners", "enrijecedor"),
    (1064, "Multiple stiffeners", "enrijecedor"),
    (11, "Bolted gusset", "nó"), (196, "Bolted gusset", "nó"),
]


def edificio():
    """Pilares P1 (a viga chega à alma) e P3 (chega à mesa), vigas V1 a V3, duas barras em linha e uma diagonal."""
    f, m = Pavimento("Fundação", 0.0, 0.0, "Fundação", id=MEU + "F"), Pavimento("Mezanino", 4.0, 4.0, "Tipo", id=MEU + "M")
    e = Edificio(nome="OBRA-1", id=MEU + "OBRA", tipo_estrutura=METALICA, pavimentos=[f, m])
    for k, (x, y, giro) in enumerate(((0, 0, 0), (6, 0, 0), (0, 5, 90), (6, 5, 90)), start=1):
        e.pilares.append(el.Pilar(f"P{k}", id=f"{MEU}P{k}", x=X0 + x, y=float(y), angulo=math.radians(giro), nasce_pavimento_id=f.id, morre_pavimento_id=m.id,
                                  lances=[el.LancePilar(m.id, perfil="HP 250 × 62,0")]))
    m.vigas = [el.Viga("V1", id=MEU + "V1", pontos=[(X0, 0.0), (X0 + 6, 0.0)], perfil="W 310 × 38,7"),
               el.Viga("V2", id=MEU + "V2", pontos=[(X0, 5.0), (X0 + 6, 5.0)], perfil="W 310 × 38,7"),
               el.Viga("V3", id=MEU + "V3", pontos=[(X0 + 2, 0.0), (X0 + 2, 5.0)], perfil="W 200 × 15,0")]
    e.barras_metalicas = [
        bm.BarraMetalica("D1", id=MEU + "D1", inicio=(X0, 0.0, 0.3), fim=(X0 + 6, 0.0, 3.6), perfil='L 2" × 1/4"', funcao="Contraventamento"),
        bm.BarraMetalica("B1", id=MEU + "B1", inicio=(X0, 9.0, 3.0), fim=(X0 + 3, 9.0, 3.0), perfil="W 310 × 38,7"),
        bm.BarraMetalica("B2", id=MEU + "B2", inicio=(X0 + 3, 9.0, 3.0), fim=(X0 + 6, 9.0, 3.0), perfil="W 310 × 38,7")]
    return e


def programa(pasta: Path) -> Path:
    exe = Path(tempfile.mkdtemp(prefix="componentes-tekla-")) / "ComponentesTekla.exe"
    csc = Path(os.environ["SystemRoot"]) / ponte.CSC
    subprocess.run([str(csc), "/nologo", "/platform:x64", f"/out:{exe}", "/r:System.Web.Extensions.dll", *(f"/r:{pasta / b}" for b in ponte.BIBLIOTECAS),
                    str(Path(__file__).with_name("ComponentesTekla.cs"))], check=True, creationflags=ponte.SEM_JANELA)
    return exe


def chamar(exe: Path, pasta: Path, comando: str, entrada=None, com_saida=True):
    saida, arquivo = exe.with_name("saida.json"), exe.with_name("entrada.json")
    args = [comando]
    if isinstance(entrada, str):
        args.append(entrada)
    elif entrada is not None:
        arquivo.write_text(json.dumps(entrada, ensure_ascii=False), encoding="utf-8")
        args.append(str(arquivo))
    r = subprocess.run([str(exe), *args, *([str(saida)] if com_saida else [])], capture_output=True, encoding="utf-8", errors="replace", timeout=300,
                       env={**os.environ, "ESTRUCTO_TEKLA_BIN": str(pasta)}, creationflags=ponte.SEM_JANELA)
    if r.returncode:
        raise RuntimeError(r.stderr.strip()[:600])
    return json.loads(saida.read_text(encoding="utf-8")) if com_saida else None


def minhas(lido):
    return {p["guid"]: p for p in lido["pecas"] if p["id"].startswith(MEU)}


def ligadas(pecas, caso):
    """(peça que recebe, as outras, ponto)."""
    def de(nome, ponta=0):
        ps = [p for p in pecas.values() if p["id"].startswith(f"{MEU}{nome}:")]
        return min(ps, key=lambda p: min(p["inicio"][ponta], p["fim"][ponta]))["guid"]
    x = 1000.0 * X0
    return {"na alma": (de("P1", 2), [de("V1")], None), "na mesa": (de("P3", 2), [de("V2")], None), "viga em viga": (de("V1"), [de("V3", 1)], None),
            "emenda": (de("B1"), [de("B2")], None), "base": (de("P1", 2), [], [x, 0.0, 0.0]), "enrijecedor": (de("V1"), [], [x + 4000.0, 0.0, 4000.0]),
            "enrijecedor no pilar": (de("P1", 2), [], [x, 0.0, 2000.0]), "nó": (de("P1", 2), [de("D1")], None)}[caso]


def main():
    saida = Path(sys.argv[1])
    so = {int(n) for n in sys.argv[sys.argv.index("--so") + 1].split(",")} if "--so" in sys.argv else None
    lido = ponte.ler()
    if not str(lido["tekla"].get("modelo", "")).startswith("EST-"):
        sys.exit("abra um modelo de teste (EST-...)")
    antes = {k: {p["guid"] for p in lido[k]} for k in ("pecas", "parafusos", "soldas")}
    pasta = ponte.pasta_do_tekla()
    exe = programa(pasta)
    do_catalogo = chamar(exe, pasta, "lista")
    print("no catálogo do Tekla:")
    for numero, nome in COMPONENTES:
        print(" ", numero, nome, "→", [(c["nome"], c["tela"], c["tipo"]) for c in do_catalogo if c["numero"] == numero])
    tudo = {"tekla": lido["tekla"].get("versao", ""), "casos": []}
    try:
        e, catalogo = edificio(), ponte.catalogo()
        envio, simples = edificio_para_tekla(e, catalogo), edificio_para_tekla(e)
        envio.pop("malha")
        feito = ponte.gravar(casar(envio, simples, lido))
        print({k: feito[k] for k in ("criadas", "atualizadas", "avisos")})
        base = ponte.ler()
        ha = {k: {p["guid"] for p in base[k]} for k in ("pecas", "parafusos", "soldas")}
        tipos = {(c["numero"], c["nome"]): c["tipo"] for c in do_catalogo}
        for numero, nome, caso in CASOS:
            if so and numero not in so:
                continue
            t = time.perf_counter()
            principal, outras, ponto = ligadas(minhas(base), caso)
            detalhe = ponto is not None
            r = {"numero": numero, "nome": nome, "caso": caso, "no_catalogo": tipos.get((numero, nome), "")}
            try:
                r.update(chamar(exe, pasta, "por", {"numero": numero, "nome": nome, "detalhe": detalhe, "principal": principal, "secundarias": outras, "ponto": ponto}))
                agora = ponte.ler()
                r["leitura"] = {"pecas": [p for p in agora["pecas"] if p["guid"] in (principal, *outras) or p["guid"] not in ha["pecas"]],
                                "perfis": agora.get("perfis", []), **{k: [p for p in agora[k] if p["guid"] not in ha[k]] for k in ("parafusos", "soldas")}}
                print(numero, nome, caso, r["posto"], r["estado"], {k: len(v) for k, v in r["leitura"].items() if k != "perfis"}, f"{time.perf_counter() - t:.1f} s", flush=True)
            except (RuntimeError, ponte.ErroDoTekla) as erro:
                r["erro"] = str(erro)
                print(numero, nome, caso, "ERRO", r["erro"][:200], flush=True)
            if r.get("posto"):
                chamar(exe, pasta, "tirar", r["guid"], com_saida=False)
            tudo["casos"].append(r)
        tudo["pecas"] = list(minhas(base).values())
    finally:
        saida.write_text(json.dumps(tudo, ensure_ascii=False), encoding="utf-8")
        lido = ponte.ler()
        ficam = [q["id"] for q in lido["pecas"] if q["id"] and not q["id"].startswith(MEU)]
        presas = [q["id"] for k in ("parafusos", "soldas") for q in lido[k] if q["id"]]
        r = ponte.gravar({"formato": "estructo-tekla", "versao": 1, "pecas": [], "manter": ficam, "ligacoes": presas, "apagar_sobras": True})
        depois = ponte.ler()
        print("tiradas:", r["apagadas"], "o resto do modelo igual:", {k: {p["guid"] for p in depois[k]} == v for k, v in antes.items()})


if __name__ == "__main__":
    main()
