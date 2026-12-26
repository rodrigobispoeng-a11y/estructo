"""EM.31: o refazer da emissão, desenho a desenho, num processo só (o que a 1ª emissão depois de atualizar o programa faz
a mais): desenhar, conferir com o guardado (`mesmo_desenho`) e trocar.

Uso: PYTHONHASHSEED=0 QT_QPA_PLATFORM=offscreen python tools/bench/refazer_por_desenho.py <raiz> <obra.estr> [pasta]
`pasta`: grava lá cada desenho refeito (DXF), para comparar duas versões. SO=texto: só os desenhos com o texto no nome;
PERFIL=arquivo: cProfile do laço (infla os tempos); SALVAR=arquivo.estr: grava a obra com os desenhos refeitos, sem a
marca (a obra de uma atualização do programa que não mudou os desenhos)."""
import os
import sys
import time

if __name__ == "__main__":
    raiz, obra = sys.argv[1:3]
    pasta = sys.argv[3] if len(sys.argv) > 3 else None
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    import random
    random.seed(0)
    from estructo.desenho import planta_folha as plf
    from estructo.modelo import arquivo
    from estructo.modelo import comandos as cm
    from estructo.modelo.revisoes import marcar_revisao
    from estructo.modelo.documentos_sob_demanda import por_id
    from estructo_ui.principal import desenhos_da_folha as ddf
    p = arquivo.abrir(obra)
    e = p.edificios[0]
    docs = por_id(e.documentos)
    folhas = {f.id: f for f in e.folhas}
    if pasta:
        os.makedirs(pasta, exist_ok=True)
    perfil = None
    if os.environ.get("PERFIL"):
        import cProfile
        perfil = cProfile.Profile()
    soma = {}
    from estructo.desenho import folha as fl
    if hasattr(fl.memoria(), "estrutura"):              # EM.31: como no processo da emissão; antes, cada planta por si
        fl.memoria().__enter__()
    for n, v in enumerate(e.vistas_folha):
        doc = docs.get(v.documento_id)
        if doc is None or doc.tipo not in (plf.TIPO_PLANTA, plf.TIPO_CORTE, plf.TIPO_NOTAS, *plf.TIPOS_DO_EDIFICIO):
            continue
        if os.environ.get("SO") and os.environ["SO"].lower() not in doc.nome.lower():
            continue
        if perfil:
            perfil.enable()
        t0 = time.perf_counter()
        try:
            dxf = ddf.refeito(p, e, folhas[v.folha_id], v, doc)
        except (ValueError, KeyError) as erro:
            print("não refeito", doc.nome, erro)
            continue
        t1 = time.perf_counter()
        if dxf is None:
            continue
        contada = []
        extra = {"contada": contada} if "contada" in plf.mesmo_desenho.__code__.co_varnames else {}
        igual = plf.mesmo_desenho(doc, dxf, **extra)
        t2 = time.perf_counter()
        if not igual:
            dif = plf.trocar_dxf(e, doc.id, dxf, **({"assinatura": contada[0]} if contada else {}))
        t3 = time.perf_counter()
        if perfil:
            perfil.disable()
        s = soma.setdefault(doc.tipo, [0, 0.0, 0.0, 0.0, 0])
        for k, x in enumerate((1, t1 - t0, t2 - t1, t3 - t2, igual)):
            s[k] += x
        print(f"{doc.tipo:12} {t1 - t0:6.2f} {t2 - t1:6.2f} {t3 - t2:6.2f} {'igual' if igual else 'TROCA'} {doc.nome}",
              flush=True)
        if not igual and os.environ.get("SALVAR"):
            cm.aplicar(e, dif)
            marcar_revisao(e, dif, p.registrar_alteracao())     # sem a revisão nova, o salvar grava o texto lido
        if pasta:
            dxf.saveas(os.path.join(pasta, f"{n:03d}.dxf"))
    for tipo, (n, *t, iguais) in soma.items():
        print(f"{tipo}: {n} desenhos, {iguais} iguais; desenhar {t[0]:.1f} s, conferir {t[1]:.1f} s, trocar {t[2]:.1f} s")
    if os.environ.get("SALVAR"):
        arquivo.salvar(p, os.environ["SALVAR"])
    if perfil:
        perfil.dump_stats(os.environ["PERFIL"])
    os._exit(0)
