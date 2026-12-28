"""AS.11g: capturas dos degraus em U dobrado, em Z, em bandeja com concreto e em chapa xadrez no 3D, no painel da macro e no relatório, com um GIF.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as11g.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from estructo.modelo import conjuntos_metalicos as cj
    from tools.bench.capturar_as11c import capturar
    capturar(sys.argv[1], "AS.11g", {
        "u-dobrado": {"degrau": cj.DOBRADO_EM_U, "prender": cj.PARAFUSADO},
        "z": {"degrau": cj.DOBRADO_EM_Z, "prender": cj.SOLDADO},
        "bandeja": {"degrau": cj.BANDEJA, "prender": cj.COM_CANTONEIRAS},
        "xadrez": {"degrau": cj.DOBRADO_EM_U, "prender": cj.COM_CANTONEIRAS, "relevo": cj.COM_RELEVO}}, "W 530 × 82,0")
