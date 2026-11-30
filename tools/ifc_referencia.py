"""IFC4 de referência do 3D (G.2, thread «Visualizador 3D»): os mesmos sólidos da `Cena3D`, para abrir o MESMO
edifício no Trimble Connect e comparar lado a lado com a vista 3D do Estructo (aparência, cores, cortes).

Ferramenta de comparação visual, não a exportação IFC do produto (perfil IFC = ADR do G03): grava a geometria
simplificada da vista (prismas com os recortes dos encontros) como IfcTriangulatedFaceSet, um elemento IFC por
sólido, agrupados por pavimento (IfcBuildingStorey). Texto STEP escrito à mão, sem dependência nova.

Uso: python -m tools.ifc_referencia <projeto.estr> <saida.ifc> [indice_do_edificio]
"""
from __future__ import annotations

import sys
import time
import uuid
from pathlib import Path

_CLASSE = {"Pilar": "IfcColumn", "Viga": "IfcBeam", "Laje": "IfcSlab", "Sapata": "IfcFooting",
           "Bloco": "IfcFooting", "Estaca": "IfcPile", "Escada": "IfcStair", "Parede": "IfcWall",
           "Muro": "IfcWall", "VigaAlavanca": "IfcBeam"}
_B64 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$"


def guid(semente: str) -> str:
    """GlobalId IFC (22 caracteres na base 64 do IFC) estável pela semente."""
    n = uuid.uuid5(uuid.NAMESPACE_URL, "estructo:" + semente).int
    s = [_B64[(n >> 126) & 0x3]]
    s += [_B64[(n >> (120 - 6 * i)) & 0x3F] for i in range(21)]
    return "".join(s)


def _txt(s: str) -> str:
    """Texto STEP: apóstrofo dobrado e acentos em \\X2\\ (ISO 10303-21)."""
    out = []
    for ch in str(s):
        if ch == "'":
            out.append("''")
        elif ch == "\\":
            out.append("\\\\")
        elif 32 <= ord(ch) < 127:
            out.append(ch)
        else:
            out.append(f"\\X2\\{ord(ch):04X}\\X0\\")
    return "'" + "".join(out) + "'"


def _num(v: float) -> str:
    s = f"{float(v):.6f}".rstrip("0")
    return s + "0" if s.endswith(".") else s


class _Step:
    def __init__(self) -> None:
        self.linhas: list[str] = []

    def add(self, texto: str) -> str:
        self.linhas.append(texto)
        return f"#{len(self.linhas)}"

    def gravar(self, caminho: Path, nome: str) -> None:
        data = time.strftime("%Y-%m-%dT%H:%M:%S")
        cab = ("ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('ViewDefinition [ReferenceView]'),'2;1');\n"
               f"FILE_NAME({_txt(nome)},'{data}',(''),(''),'Estructo','Estructo','');\n"
               "FILE_SCHEMA(('IFC4'));\nENDSEC;\nDATA;\n")
        corpo = "".join(f"#{i}={t};\n" for i, t in enumerate(self.linhas, 1))
        caminho.write_text(cab + corpo + "ENDSEC;\nEND-ISO-10303-21;\n", encoding="ascii")


def _nomes(edificio) -> dict[str, str]:
    """ID → nome do elemento (P1, V3, L2…), varrendo os objetos do edifício que têm `id` e `nome`."""
    nomes: dict[str, str] = {}
    vistos: set[int] = set()

    def visitar(obj, prof: int = 0) -> None:
        if prof > 6 or id(obj) in vistos or isinstance(obj, (str, int, float, bool, bytes)) or obj is None:
            return
        vistos.add(id(obj))
        if isinstance(obj, dict):
            for v in obj.values():
                visitar(v, prof + 1)
            return
        if isinstance(obj, (list, tuple, set, frozenset)):
            for v in obj:
                visitar(v, prof + 1)
            return
        if not hasattr(obj, "__dict__") and not hasattr(obj, "__dataclass_fields__"):
            return
        i, n = getattr(obj, "id", None), getattr(obj, "nome", None)
        if isinstance(i, str) and isinstance(n, str) and n and i not in nomes:
            nomes[i] = n
        for v in getattr(obj, "__dict__", {}).values():
            visitar(v, prof + 1)

    visitar(edificio)
    return nomes


def exportar(edificio, caminho: str | Path, nome_projeto: str = "Estructo") -> int:
    """Grava o IFC dos sólidos visíveis da `Cena3D` do edifício. Devolve o número de elementos gravados."""
    from estructo.cena3d import Cena3D
    from estructo_ui.vista3d.malha import _peca

    cena = Cena3D()
    cena.carregar(edificio)
    # 27/11/2026 (Eng. Rodrigo: «os elementos devem ser cortados na face»): os sólidos RECORTADOS que a vista desenha
    # (pilar > viga > laje, estaca na face do bloco), e não os simplificados do ADR-0006, que se sobrepõem e davam
    # faces coincidentes (linhas serrilhadas) e arestas faltando nos encontros no Trimble
    prismas = sorted(cena.exibidos.values(), key=lambda p: p.id)
    f = _Step()
    pessoa = f.add("IFCPERSON($,'Estructo',$,$,$,$,$,$)")
    org = f.add("IFCORGANIZATION($,'Estructo',$,$,$)")
    po = f.add(f"IFCPERSONANDORGANIZATION({pessoa},{org},$)")
    app = f.add(f"IFCAPPLICATION({org},'0.1','Estructo','Estructo')")
    dono = f.add(f"IFCOWNERHISTORY({po},{app},$,.ADDED.,$,$,$,{int(time.time())})")
    origem = f.add("IFCCARTESIANPOINT((0.,0.,0.))")
    eixo_z = f.add("IFCDIRECTION((0.,0.,1.))")
    eixo_x = f.add("IFCDIRECTION((1.,0.,0.))")
    lugar = f.add(f"IFCAXIS2PLACEMENT3D({origem},{eixo_z},{eixo_x})")
    ctx = f.add(f"IFCGEOMETRICREPRESENTATIONCONTEXT($,'Model',3,1.E-05,{lugar},$)")
    sub = f.add(f"IFCGEOMETRICREPRESENTATIONSUBCONTEXT('Body','Model',*,*,*,*,{ctx},$,.MODEL_VIEW.,$)")
    un = [f.add("IFCSIUNIT(*,.LENGTHUNIT.,$,.METRE.)"), f.add("IFCSIUNIT(*,.AREAUNIT.,$,.SQUARE_METRE.)"),
          f.add("IFCSIUNIT(*,.VOLUMEUNIT.,$,.CUBIC_METRE.)"), f.add("IFCSIUNIT(*,.PLANEANGLEUNIT.,$,.RADIAN.)")]
    unidades = f.add(f"IFCUNITASSIGNMENT(({','.join(un)}))")
    projeto = f.add(f"IFCPROJECT('{guid('projeto:' + edificio.id)}',{dono},{_txt(nome_projeto)},$,$,$,$,"
                    f"({ctx}),{unidades})")
    lp_site = f.add(f"IFCLOCALPLACEMENT($,{lugar})")
    site = f.add(f"IFCSITE('{guid('site:' + edificio.id)}',{dono},'Terreno',$,$,{lp_site},$,$,.ELEMENT.,$,$,$,$,$)")
    lp_edif = f.add(f"IFCLOCALPLACEMENT({lp_site},{lugar})")
    edif = f.add(f"IFCBUILDING('{guid('edificio:' + edificio.id)}',{dono},{_txt(edificio.nome)},$,$,{lp_edif},$,$,"
                 ".ELEMENT.,$,$,$)")
    f.add(f"IFCRELAGGREGATES('{guid('agr1:' + edificio.id)}',{dono},$,$,{projeto},({site}))")
    f.add(f"IFCRELAGGREGATES('{guid('agr2:' + edificio.id)}',{dono},$,$,{site},({edif}))")

    # material e cor (cinza concreto, para o Trimble não pintar cada classe de uma cor)
    rgb = f.add("IFCCOLOURRGB($,0.75,0.75,0.73)")
    render = f.add(f"IFCSURFACESTYLESHADING({rgb},0.)")
    estilo = f.add(f"IFCSURFACESTYLE('Concreto',.BOTH.,({render}))")
    material = f.add("IFCMATERIAL('Concreto armado',$,'Concrete')")

    pavimentos = {pav.id: pav for pav in edificio.pavimentos}
    nomes = _nomes(edificio)
    andares: dict[str, tuple[str, str]] = {}
    filhos: dict[str, list[str]] = {}
    for pav in sorted(edificio.pavimentos, key=lambda p: getattr(p, "cota", 0.0)):
        cota = float(getattr(pav, "cota", 0.0) or 0.0)
        pt = f.add(f"IFCCARTESIANPOINT((0.,0.,{_num(cota)}))")
        lp = f.add(f"IFCLOCALPLACEMENT({lp_edif},{f.add(f'IFCAXIS2PLACEMENT3D({pt},$,$)')})")
        st = f.add(f"IFCBUILDINGSTOREY('{guid('pav:' + pav.id)}',{dono},{_txt(pav.nome)},$,$,{lp},$,$,.ELEMENT.,"
                   f"{_num(cota)})")
        andares[pav.id] = (st, lp)
        filhos[st] = []
    if andares:
        f.add(f"IFCRELAGGREGATES('{guid('agr3:' + edificio.id)}',{dono},$,$,{edif},"
              f"({','.join(s for s, _ in andares.values())}))")
    sem_andar: list[str] = []
    elementos = []
    for p in prismas:
        v, t, _a = _peca(p)
        if not len(t):
            continue
        pts = ",".join(f"({_num(x)},{_num(y)},{_num(z)})" for x, y, z in v)
        lista = f.add(f"IFCCARTESIANPOINTLIST3D(({pts}),$)")
        idx = ",".join(f"({a + 1},{b + 1},{c + 1})" for a, b, c in t)
        face = f.add(f"IFCTRIANGULATEDFACESET({lista},$,.T.,({idx}),$)")
        f.add(f"IFCSTYLEDITEM({face},({estilo}),$)")
        rep = f.add(f"IFCSHAPEREPRESENTATION({sub},'Body','Tessellation',({face}))")
        forma = f.add(f"IFCPRODUCTDEFINITIONSHAPE($,$,({rep}))")
        st, lp_pav = andares.get(p.pavimento_id, (None, lp_edif))
        # coordenadas absolutas: posição do elemento na origem do edifício (o andar já tem a cota; os pontos não)
        lp = f.add(f"IFCLOCALPLACEMENT({lp_edif},{lugar})")
        classe = _CLASSE.get(p.tipo, "IfcBuildingElementProxy")
        nome = _txt(nomes.get(p.elemento_id) or p.tipo)
        g = guid("solido:" + p.id)
        if classe == "IfcBuildingElementProxy":
            el = f.add(f"IFCBUILDINGELEMENTPROXY('{g}',{dono},{nome},{_txt(p.tipo)},$,{lp},{forma},$,$)")
        elif classe in ("IfcStair",):
            el = f.add(f"IFCSTAIR('{g}',{dono},{nome},{_txt(p.tipo)},$,{lp},{forma},$,$)")
        else:
            el = f.add(f"{classe.upper()}('{g}',{dono},{nome},{_txt(p.tipo)},$,{lp},{forma},$,$)")
        elementos.append(el)
        (filhos[st] if st else sem_andar).append(el)
        pav = pavimentos.get(p.pavimento_id)
        props = [f.add(f"IFCPROPERTYSINGLEVALUE('ID Estructo',$,IFCLABEL({_txt(p.elemento_id)}),$)"),
                 f.add(f"IFCPROPERTYSINGLEVALUE('Tipo',$,IFCLABEL({_txt(p.tipo)}),$)"),
                 f.add(f"IFCPROPERTYSINGLEVALUE('Pavimento',$,IFCLABEL({_txt(pav.nome if pav else '')}),$)"),
                 f.add(f"IFCPROPERTYSINGLEVALUE('Volume',$,IFCVOLUMEMEASURE({_num(p.volume)}),$)")]
        pset = f.add(f"IFCPROPERTYSET('{guid('pset:' + p.id)}',{dono},'Estructo',$,({','.join(props)}))")
        f.add(f"IFCRELDEFINESBYPROPERTIES('{guid('rdp:' + p.id)}',{dono},$,$,({el}),{pset})")
    for st, els in filhos.items():
        if els:
            f.add(f"IFCRELCONTAINEDINSPATIALSTRUCTURE('{guid('cont:' + st)}',{dono},$,$,({','.join(els)}),{st})")
    if sem_andar:
        f.add(f"IFCRELCONTAINEDINSPATIALSTRUCTURE('{guid('cont:edif')}',{dono},$,$,({','.join(sem_andar)}),{edif})")
    if elementos:
        f.add(f"IFCRELASSOCIATESMATERIAL('{guid('mat:' + edificio.id)}',{dono},$,$,({','.join(elementos)}),"
              f"{material})")
    f.gravar(Path(caminho), Path(caminho).name)
    return len(elementos)


def main() -> None:
    from estructo.modelo.arquivo import abrir
    projeto = abrir(sys.argv[1])
    indice = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    edificio = projeto.edificios[indice]
    n = exportar(edificio, sys.argv[2], getattr(getattr(projeto, "obra", None), "nome", "Estructo") or "Estructo")
    print(f"{sys.argv[2]}: {n} elementos ({edificio.nome})")


if __name__ == "__main__":
    main()
