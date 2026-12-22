"""Planta desenhada pela placa de vídeo (M1c, ADR-0018, protótipo de 12/12/2026; desligado por padrão).

O `QGraphicsView` da planta continua dono de tudo (itens, clique, seleção, snaps, comandos); muda só QUEM pinta:

1. A cena fica guardada na memória da placa (`CenaNaPlaca`): traços e triângulos de todos os itens estáveis, num
   buffer só. Zoom, arrasto e qualquer quadro em que a cena não mudou só trocam a matriz: a placa redesenha tudo em
   menos de 1 ms (notebook do Eng. Rodrigo, RTX 3070, 60–70 mil segmentos em 0,3 ms no 2º diagnóstico).
2. A cena avisa o que mudou (`QGraphicsScene.changed`, com as regiões). Antes do quadro seguinte, só os itens
   daquelas regiões são conferidos e, se mudaram, refeitos (`ler_item`); os demais ficam como estão.
3. A camada transitória continua pintada pelo Qt por cima, sem voltar a pintar a planta: os itens da cena que a placa
   não guarda (brilho, grips, itens que ignoram a escala: `sobrepostos`) e a cena à parte da M1a (`canvas.camada`:
   prévia do lançamento, elástico, caixa de seleção, contornos do Mover, marcador do snap, leitura), no mesmo quadro
   e também quando o Qt pinta a cena (montando, mudança grande, placa com erro). A imagem guardada da M1a sai.

Ligada por padrão na IU.F78 (13/12/2026) e DESLIGADA de novo na IU.F86 (14/12/2026, Eng. Rodrigo: «muitos problemas
têm ocorrido depois disso»; pavimento fixo, pré-seleção, Mover e caixa de seleção falharam no notebook). Liga só com
`ESTRUCTO_PLANTA_PLACA=1`, na planta do modelador e onde há OpenGL 3.3 (`disponivel`), até passar num roteiro de gestos
em janela real com o mouse de verdade.
Profundidade: cada item tem a sua ordem de empilhamento do Qt (`scene.items(AscendingOrder)`); a placa desenha os
preenchimentos opacos, depois os traços, depois os preenchimentos transparentes, com teste de profundidade, e o
resultado sai na mesma ordem do Qt para tudo o que é opaco.
"""
from __future__ import annotations

import itertools
import os
import time

import numpy as np
import shiboken6
from PySide6.QtCore import QCoreApplication, QEvent, QRectF, Qt, QTimer
from PySide6.QtGui import QOpenGLContext, QPainter, QRegion, QSurfaceFormat
from PySide6.QtGui import QOffscreenSurface
from PySide6.QtOpenGL import (QOpenGLBuffer, QOpenGLShader, QOpenGLShaderProgram, QOpenGLTimerQuery,
                              QOpenGLVertexArrayObject)
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtWidgets import QGraphicsView, QStyleOptionGraphicsItem

from estructo_ui.desenho2d import placa_tracos as pt

EXATAS_MAX = 48                     # consultas exatas à cena por quadro antes de desistir e remontar em fatias
MEDIR = os.environ.get("ESTRUCTO_PLACA_MEDIR", "") not in ("", "0")
# IU.F77: diagnóstico (tools/medir_planta_placa.py): guarda o que está na memória da placa em 3 momentos do quadro
# (depois do fundo, depois do desenho da placa, no fim), para separar «a placa não desenhou» de «a captura perdeu»
DIAG = os.environ.get("ESTRUCTO_PLACA_DIAG", "") not in ("", "0")
# IU.F77: as correções desta fatia podem ser desligadas uma a uma para achar o que um driver não aceita (medida na
# Intel UHD): ESTRUCTO_PLACA_SEM=tracejado,divisor,fundo
_SEM = {n.strip() for n in os.environ.get("ESTRUCTO_PLACA_SEM", "").split(",") if n.strip()}
_LIGADO = {n: n not in _SEM for n in ("tracejado", "divisor", "fundo")}
AMOSTRAS = 4                 # antisserrilhado por amostragem múltipla (MSAA 4×)
# IU.F77: perfil do contexto = NÚCLEO. No de compatibilidade, na Intel UHD (driver 30.0.101.1273) tudo o que o QPainter
# pinta na vista da placa sumia (GL_INVALID_OPERATION a cada quadro: fundo, grade, marcadores, camada); no núcleo o
# QPainter do Qt usa o VAO dele e fica certo na Intel, na RTX e no Mesa. ESTRUCTO_PLACA_PERFIL=compat volta ao antigo.
PERFIL = (QSurfaceFormat.OpenGLContextProfile.CompatibilityProfile
          if os.environ.get("ESTRUCTO_PLACA_PERFIL", "core").strip().lower() == "compat"
          else QSurfaceFormat.OpenGLContextProfile.CoreProfile)


def ligada() -> bool:
    """IU.F86: desligada por padrão; ESTRUCTO_PLANTA_PLACA=1 liga (os testes da placa ligam)."""
    return os.environ.get("ESTRUCTO_PLANTA_PLACA", "0").strip() == "1"


_DISPONIVEL: bool | None = None


def disponivel() -> bool:
    """Há OpenGL 3.3 nesta máquina? (contexto de teste fora da tela, uma vez por sessão). Sem ele, a planta fica
    com o desenho do Qt de hoje: área de trabalho remota, máquina virtual, driver antigo."""
    global _DISPONIVEL
    if _DISPONIVEL is None:
        fmt = QSurfaceFormat()
        fmt.setVersion(3, 3)
        fmt.setProfile(PERFIL)
        ctx = QOpenGLContext()
        ctx.setFormat(fmt)
        superficie = QOffscreenSurface()
        superficie.setFormat(fmt)
        superficie.create()
        ok = ctx.create() and ctx.format().version() >= (3, 3) and superficie.isValid()
        if ok:
            ok = ctx.makeCurrent(superficie)
            if ok:
                ctx.doneCurrent()
        _DISPONIVEL = bool(ok)
    return _DISPONIVEL


_VS_TRACO = """#version 330 core
layout(location = 0) in vec2 a_p0;
layout(location = 1) in vec2 a_p1;
layout(location = 2) in vec4 a_cor;
layout(location = 3) in vec4 a_par;
layout(location = 4) in vec4 a_tr0;
layout(location = 5) in vec4 a_tr1;
layout(location = 6) in vec4 a_qm;
uniform mat3 u_T;
uniform vec2 u_tam;
uniform float u_escala;
uniform vec4 u_janela;
uniform float u_tracejado_qt;
out vec4 v_cor;
out float v_dist;
flat out vec4 v_tr0;
flat out vec4 v_tr1;
flat out vec4 v_qt;
flat out vec4 v_qt2;
const vec2 CANTOS[6] = vec2[6](vec2(0, -1), vec2(1, -1), vec2(1, 1), vec2(0, -1), vec2(1, 1), vec2(0, 1));
// IU.F77: o tracejado da caneta fina (cosmética até 1 px, ou de largura na tela até 1 px) é o do QCosmeticStroker do
// Qt (qcosmeticstroker.cpp, Qt 6): padrão em 1/64 de pixel (int(v*64), mínimo 1), contado pixel a pixel no eixo maior
// da linha, a partir do começo do segmento recortado pela janela (clipLine, limites -1 .. largura+1), com as pontas
// quadradas meio pixel além (capAdjust) e o resto do padrão passando de um segmento ao outro do mesmo subcaminho.
// Com o padrão todo menor que 1 pixel, o Qt avança um elemento por pixel (Dasher::adjust): pontilhado de 2 pixels.
bool recortar(inout vec2 a, inout vec2 b, vec4 lim) {
    if (a.x < lim.x) { if (b.x <= lim.x) return false; a.y += (b.y - a.y) / (b.x - a.x) * (lim.x - a.x); a.x = lim.x; }
    else if (a.x > lim.z) { if (b.x >= lim.z) return false; a.y += (b.y - a.y) / (b.x - a.x) * (lim.z - a.x); a.x = lim.z; }
    if (b.x < lim.x) { b.y += (b.y - a.y) / (b.x - a.x) * (lim.x - b.x); b.x = lim.x; }
    else if (b.x > lim.z) { b.y += (b.y - a.y) / (b.x - a.x) * (lim.z - b.x); b.x = lim.z; }
    if (a.y < lim.y) { if (b.y <= lim.y) return false; a.x += (b.x - a.x) / (b.y - a.y) * (lim.y - a.y); a.y = lim.y; }
    else if (a.y > lim.w) { if (b.y >= lim.w) return false; a.x += (b.x - a.x) / (b.y - a.y) * (lim.w - a.y); a.y = lim.w; }
    if (b.y < lim.y) { b.x += (b.x - a.x) / (b.y - a.y) * (lim.y - b.y); b.y = lim.y; }
    else if (b.y > lim.w) { b.x += (b.x - a.x) / (b.y - a.y) * (lim.w - b.y); b.y = lim.w; }
    return true;
}
void main() {
    vec2 q0 = (u_T * vec3(a_p0, 1.0)).xy;
    vec2 q1 = (u_T * vec3(a_p1, 1.0)).xy;
    vec2 d = q1 - q0;
    float L = length(d);
    vec2 t = L > 1e-6 ? d / L : vec2(1.0, 0.0);
    vec2 n = vec2(-t.y, t.x);
    float sinais = a_par.y;
    bool cosm = mod(sinais, 2.0) >= 1.0;
    bool pontas = sinais >= 2.0;
    float w = cosm ? a_par.x : a_par.x * u_escala;
    float alfa = clamp(w, 0.0, 1.0);
    float wq = max(w, 1.0);
    float ext = pontas && wq > 1.5 ? wq * 0.5 : 0.0;
    vec2 c = CANTOS[gl_VertexID];
    float s = c.x * 2.0 - 1.0;
    vec2 p = mix(q0, q1, c.x) + t * s * ext + n * c.y * wq * 0.5;
    float unidade = cosm ? max(a_par.x, 1.0) : max(a_par.x * u_escala, 1e-6);
    v_dist = (a_par.z * u_escala + c.x * L + s * ext) / unidade;
    v_cor = vec4(a_cor.rgb, a_cor.a * alfa);
    v_tr0 = a_tr0;
    v_tr1 = a_tr1;
    v_qt = vec4(0.0);
    v_qt2 = vec4(0.0);
    float e[8] = float[8](a_tr0.x, a_tr0.y, a_tr0.z, a_tr0.w, a_tr1.x, a_tr1.y, a_tr1.z, a_tr1.w);
    int ne = 0;
    float total = 0.0;
    for (int i = 0; i < 8; i++) {
        e[i] = e[i] > 0.0 ? max(1.0, floor(e[i] * 64.0 + 0.5)) : 0.0;     // já vem em 1/64 (campos_do_traco)
        if (e[i] > 0.0) ne = i + 1;
        total += e[i];
    }
    if (ne > 0 && w <= 1.0 && u_tracejado_qt > 0.5) {
        vec2 a = q0 + u_janela.xy, b = q1 + u_janela.xy;          // na imagem da janela (o aparelho do Qt)
        vec4 lim = vec4(-1.0, -1.0, u_janela.z + 1.0, u_janela.w + 1.0);
        if (recortar(a, b, lim)) {
            vec2 a64 = trunc(a * 64.0), b64 = trunc(b * 64.0);    // toF26Dot6
            vec2 dd = b64 - a64;
            bool hor = !(abs(dd.x) < abs(dd.y));
            float ia = hor ? a64.x : a64.y, ib = hor ? b64.x : b64.y;
            bool troca = ia > ib;
            int fl = int(a_qm.y + 0.5);
            bool capI = pontas && (fl & 1) != 0, capF = pontas && (fl & 2) != 0;
            float lo = min(ia, ib) - ((troca ? capF : capI) ? 32.0 : 0.0);
            float hi = max(ia, ib) + ((troca ? capI : capF) ? 32.0 : 0.0);
            float P = floor(a_qm.x * u_escala * 64.0 + 0.5) + ((fl & 4) != 0 ? 32.0 : 0.0);
            float fr = lo - 64.0 * floor(lo / 64.0);
            float o = troca ? total - P - (hi - lo) - (fr - 32.0) : P - (fr - 32.0);
            o = mod(o, total);
            int idx = 0;
            float acc = 0.0;
            for (int i = 0; i < 7; i++) {
                if (i >= ne - 1) break;
                acc += troca ? e[ne - 1 - i] : e[i];
                if (o >= acc) idx = i + 1; else break;
            }
            v_qt = vec4(1.0, hor ? 1.0 : 0.0, o, float(idx));
            v_qt2 = vec4(floor(lo / 64.0), total, float(ne), (troca ? 0.0 : 1.0) + (total <= 64.0 ? 2.0 : 0.0));
        } else {
            v_qt = vec4(2.0, 0.0, 0.0, 0.0);                       // fora da janela: o Qt não desenha
        }
    }
    gl_Position = vec4(p.x / u_tam.x * 2.0 - 1.0, 1.0 - p.y / u_tam.y * 2.0, a_par.w, 1.0);
}
"""

_FS_TRACO = """#version 330 core
in vec4 v_cor;
in float v_dist;
flat in vec4 v_tr0;
flat in vec4 v_tr1;
flat in vec4 v_qt;
flat in vec4 v_qt2;
uniform vec2 u_tam;
uniform vec4 u_janela;
out vec4 cor;
void main() {
    float v[8] = float[8](v_tr0.x, v_tr0.y, v_tr0.z, v_tr0.w, v_tr1.x, v_tr1.y, v_tr1.z, v_tr1.w);
    if (v_qt.x > 1.5) discard;
    if (v_qt.x > 0.5) {                     // caneta fina: como o QCosmeticStroker (ver o sombreador dos vértices)
        int ne = int(v_qt2.z + 0.5);
        bool frente = mod(v_qt2.w, 2.0) > 0.5;
        bool porPixel = v_qt2.w > 1.5;
        vec2 pix = vec2(gl_FragCoord.x, u_tam.y - gl_FragCoord.y) + u_janela.xy;
        float k = floor(v_qt.y > 0.5 ? pix.x : pix.y) - v_qt2.x;
        int idx;
        if (porPixel) {
            idx = int(mod(v_qt.w + k, float(ne)));
        } else {
            float total = v_qt2.y;
            float o = mod(v_qt.z + 64.0 * k, total);
            float acc = 0.0;
            idx = ne - 1;
            for (int i = 0; i < 8; i++) {
                if (i >= ne - 1) break;
                acc += max(1.0, floor((frente ? v[i] : v[ne - 1 - i]) * 64.0 + 0.5));
                if (o < acc) { idx = i; break; }
            }
        }
        bool liga = frente ? (idx % 2 == 0) : (idx % 2 == 1);
        if (!liga) discard;
        cor = v_cor;
        return;
    }
    float total = dot(v_tr0, vec4(1.0)) + dot(v_tr1, vec4(1.0));
    if (total > 0.0) {
        float m = mod(v_dist, total);
        float acc = 0.0;
        for (int i = 0; i < 8; i++) {
            acc += v[i];
            if (m < acc) { if (i % 2 == 1) discard; break; }
        }
    }
    cor = v_cor;
}
"""

_VS_FUNDO = """#version 330 core
layout(location = 0) in vec2 a_p;
layout(location = 1) in float a_z;
layout(location = 2) in float a_padrao;
layout(location = 3) in vec4 a_cor;
uniform mat3 u_T;
uniform vec2 u_tam;
out vec4 v_cor;
flat out float v_padrao;
void main() {
    vec2 q = (u_T * vec3(a_p, 1.0)).xy;
    v_cor = a_cor;
    v_padrao = a_padrao;
    gl_Position = vec4(q.x / u_tam.x * 2.0 - 1.0, 1.0 - q.y / u_tam.y * 2.0, a_z, 1.0);
}
"""

_FS_FUNDO = """#version 330 core
in vec4 v_cor;
flat in float v_padrao;
uniform float u_dpr;
out vec4 cor;
void main() {
    int pad = int(v_padrao + 0.5);
    if (pad != 0) {
        ivec2 f = ivec2(floor(gl_FragCoord.xy / u_dpr));
        int x = f.x & 7, y = f.y & 7;
        bool h = y == 0, v = x == 0, b = ((x + y) & 7) == 0, fd = ((x - y) & 7) == 0;
        bool tinta = pad == 1 ? h : pad == 2 ? v : pad == 3 ? (h || v) : pad == 4 ? b : pad == 5 ? fd : (b || fd);
        if (!tinta) discard;
    }
    cor = v_cor;
}
"""


FATIA_ITENS = 1200           # itens lidos por vez na montagem em segundo plano (~25–40 ms na nuvem)


class CenaNaPlaca:
    """O que a placa guarda de uma cena.

    - `tracos`/`vertices`: os buffers que vão para a placa, já na ordem de pintura (profundidade decrescente), com o
      dono de cada registro em `dono_tr`/`dono_v` (chave `id(item)`; o item fica guardado em `itens` para o wrapper
      do PySide não mudar de id).
    - `chave`: a posição de cada item no empilhamento do Qt, em número real. A montagem inteira dá posições com folga
      entre elas; item novo ou com Z mudado entra entre os vizinhos que a cena mostra na mesma região
      (`scene.items(região, ordem crescente)`). Só os itens que se cruzam precisam da ordem certa entre si.
    - Montagem inteira (troca de pavimento) em fatias no tempo ocioso (`montar_um_pouco`): enquanto não termina, o Qt
      pinta como hoje (`pronta` falso), e a troca de pavimento não fica mais lenta.
    - Comando: só os itens das regiões que mudaram são lidos de novo; os registros deles saem dos buffers e os novos
      entram no lugar pela profundidade (busca binária), sem refazer o resto.
    """

    _serie = itertools.count(1)

    def __init__(self, cena) -> None:
        self.cena = cena
        # 13/12/2026 (Rodrigo: «o pavimento fica fixo»): a versão recomeça em toda cena nova; o desenhador confere
        # também QUAL cena enviou (a troca de pavimento põe a cena guardada de outro pavimento no canvas, M2b)
        self.serie = next(self._serie)
        self.pendentes: list[QRectF] = []
        self.pronta = False
        self._montagem = None                   # gerador da montagem em fatias
        self.itens: dict[int, list] = {}        # chave → [item, tipo, assinatura]
        # 13/12/2026 (Rodrigo: «a pré-seleção não está funcionando»): os itens guardados como NADA (escondidos, como o
        # brilho da pré-seleção) não têm caixa; quando aparecem dentro da caixa de itens guardados (o brilho dentro do
        # pilar), a região ficava «explicada» por eles e o escondido não era lido de novo. São poucos: toda
        # atualização com regiões os lê de novo.
        self.escondidos: set[int] = set()
        self.chave: dict[int, float] = {}
        self.caixa: dict[int, tuple] = {}
        self.caixa_qt: dict[int, tuple] = {}     # caixa de cada item na cena, como o Qt a manda nos avisos
        self.por_caixa_qt: dict[tuple, set] = {}
        self.sobrepostos: list = []
        self.origem = (0.0, 0.0)
        self.k_total = 1.0
        self.tracos = np.zeros(0, pt.TRACO)
        self.dono_tr = np.zeros(0, np.int64)
        self.vertices = np.zeros(0, pt.VERTICE)
        self.dono_v = np.zeros(0, np.int64)
        self._caixas_sujas = True
        self._chaves_arr = np.zeros(0, np.int64)
        self._caixas_arr = np.zeros((0, 4))
        self.versao = 0
        self.medidas: dict[str, float] = {}
        self.tirados: set[int] = set()          # itens tirados da cena desde o último quadro (pela CenaPlanta)
        self.motivos: dict = {}
        self.novos: list = []                   # itens postos na cena desde o último quadro (pela CenaPlanta)
        self.ao_mudar = None                    # o que a vista faz quando a cena muda (repintar)
        # Ligada ao `changed` o tempo todo, a cena troca as regiões por «mudou tudo» sempre que um item sai dela ou
        # muda de geometria com a caixa nula (caminho vazio: prévias, cargas sem área; QGraphicsItem::
        # prepareGeometryChange e QGraphicsScenePrivate::markDirty, ramos de compatibilidade do Qt 4.4). A
        # CenaPlanta liga o aviso só enquanto o Qt processa os itens sujos e emite as regiões (eventos MetaCall da
        # cena): ali cada item sujo vira a sua caixa; os itens tirados vêm por `antes_de_tirar`.
        self._ligada_sempre = not hasattr(cena, "placa")
        if self._ligada_sempre:
            cena.changed.connect(self._mudou)
        else:
            cena.placa = self
            # Sem ninguém ligado ao `changed`, a cena manda as mudanças direto às vistas e pode ficar com um aviso
            # pendente que nunca sai (medido na planta da OBRA-7: nenhum `changed` depois de ligar); um aviso na
            # fila destrava e daí em diante as regiões chegam.
            from PySide6.QtCore import QMetaObject
            QMetaObject.invokeMethod(cena, "_q_emitUpdated", Qt.ConnectionType.QueuedConnection)
        self.refazer_tudo()

    def _mudou(self, regioes) -> None:
        # as vistas ligadas ao `changed` (o Qt as liga quando alguém se liga) saem: quem repinta é `ao_mudar`
        self._desligar_vistas()
        if self.pronta or self._montagem is not None:
            # no meio da montagem as regiões ficam para a atualização logo depois dela: recomeçar a cada aviso não
            # deixava a montagem terminar enquanto algo mudava na cena (notebook, LAZER da OBRA-7, 13/12/2026)
            self.pendentes.extend(QRectF(r) for r in regioes)
        if self.ao_mudar is not None:
            self.ao_mudar()

    def _desligar_vistas(self) -> None:
        from PySide6.QtCore import QObject, SIGNAL, SLOT
        cena = self.cena
        if not shiboken6.isValid(cena):
            # CN.1 (16/12/2026, registro do notebook: 14× «Internal C++ object (CenaPlanta) already deleted» ao fechar
            # a planta): a cena já foi destruída pelo Qt; não há vista ligada a ela para desligar
            return
        if cena.receivers(SIGNAL("changed(QList<QRectF>)")) > 1:
            for v in cena.views():
                QObject.disconnect(cena, SIGNAL("changed(QList<QRectF>)"), v, SLOT("updateScene(QList<QRectF>)"))

    _avisando = False

    def ligar_aviso(self) -> None:
        """A cena vai processar os itens sujos ou emitir as regiões (CenaPlanta.event): liga o `changed`."""
        if not self._avisando:
            self.cena.changed.connect(self._mudou)
            self._avisando = True

    def desligar_aviso(self) -> None:
        if self._avisando or self._ligada_sempre:
            try:
                self.cena.changed.disconnect(self._mudou)
            except (RuntimeError, TypeError):
                pass
            self._avisando = self._ligada_sempre = False
        self._desligar_vistas()

    def soltar(self) -> None:
        """A vista largou esta cena (ou o programa vai fechar): solta o aviso e as referências aos itens. Guardar
        itens da cena depois que ela some derruba o PySide ao fechar (medido: falha de segmentação na saída)."""
        self.desligar_aviso()
        if shiboken6.isValid(self.cena) and getattr(self.cena, "placa", None) is self:
            self.cena.placa = None
        self.itens.clear()
        self.escondidos = set()
        self.sobrepostos = []
        self.novos = []
        self.pronta = False

    def antes_de_tirar(self, item) -> None:
        """A cena vai tirar o item: ele e os filhos vão para `tirados` (o `changed` não traz a caixa de quem sai)."""
        pilha = [item]
        while pilha:
            it = pilha.pop()
            self.tirados.add(id(it))
            pilha.extend(it.childItems())

    def posto(self, item) -> None:
        """A CenaPlanta pôs o item na cena (o `changed` traz a caixa dele, mas achar quem está nela custa caro)."""
        if self.pronta or self._montagem is not None:
            self.novos.append(item)

    def depois_de_tirar(self) -> None:
        if self.ao_mudar is not None:
            self.ao_mudar()

    def refazer_tudo(self) -> None:
        self.pronta = False
        self.pendentes.clear()
        self.tirados = set()
        self.novos = []
        self._montagem = None

    def _profundidade(self, chave: float) -> float:
        return 1.0 - 2.0 * (chave + 1.0) / (self.k_total + 2.0)

    # --- montagem inteira, em fatias ------------------------------------------------------------------------------
    def montar_um_pouco(self) -> bool:
        """Avança a montagem inteira uma fatia. Devolve se terminou."""
        if self.pronta:
            return True
        t0 = time.perf_counter()
        if self._montagem is None:
            # antes de começar, a cena avisa o que já estava sujo (o redesenho que pediu a montagem): esses avisos são
            # de itens que a montagem vai ler como estão agora; depois disso, só o que mudar durante a montagem fica
            QCoreApplication.sendPostedEvents(self.cena, QEvent.Type.MetaCall.value)
            self._montagem = self._montar()
        try:
            next(self._montagem)
        except StopIteration:
            self._montagem = None
            self.pronta = True
        self.medidas["montar_tudo_ms"] = self.medidas.get("montar_tudo_ms", 0.0) + (time.perf_counter() - t0) * 1000
        return self.pronta

    def montar_tudo_agora(self) -> None:
        self.refazer_tudo()
        self.medidas["montar_tudo_ms"] = 0.0
        while not self.montar_um_pouco():
            pass

    def _montar(self):
        self.medidas["montar_tudo_ms"] = 0.0
        self.medidas["fatias"] = 0
        # o que mudar daqui em diante (entre as fatias) fica anotado e vai para a atualização depois da montagem
        self.pendentes = []
        self.tirados = set()
        self.novos = []
        r = self.cena.sceneRect()
        self.origem = (round(r.center().x(), 0), round(r.center().y(), 0))
        todos = self.cena.items(Qt.SortOrder.AscendingOrder)
        n = len(todos)
        self.k_total = 4.0 * n + 2.0
        itens, chave, lote = {}, {}, pt.novo_lote()
        sobrepostos = []
        caixas_qt: dict = {}
        for i0 in range(0, n, FATIA_ITENS):
            for k in range(i0, min(n, i0 + FATIA_ITENS)):
                item = todos[k]
                if not shiboken6.isValid(item) or item.scene() is not self.cena:
                    continue                    # apagado entre as fatias: o `changed` dele recomeça a montagem
                c = id(item)
                tipo, assinatura = pt.ler_item(lote, item, c)
                itens[c] = [item, tipo, assinatura]
                if tipo != pt.NADA:
                    caixas_qt[c] = _chave_do_item(item)
                chave[c] = float(n + 2 * k)
                if tipo == pt.QT:
                    sobrepostos.append(item)
            self.medidas["fatias"] += 1
            yield
        self.itens, self.chave, self.sobrepostos = itens, chave, sobrepostos
        self.escondidos = {c for c, g in itens.items() if g[1] == pt.NADA}
        self.caixa_qt, self.por_caixa_qt = caixas_qt, {}
        for c, k in caixas_qt.items():
            self.por_caixa_qt.setdefault(k, set()).add(c)
        self.caixa = {}
        tr, d_tr, vs, d_v = self._registros(lote)
        self.tracos, self.dono_tr = self._ordenados(tr, d_tr)
        self.vertices, self.dono_v = self._ordenados_tri(vs, d_v)
        self._caixas_sujas = True
        self.versao += 1

    def _registros(self, lote):
        """Monta os registros do lote, com a profundidade de cada item, e guarda as caixas."""
        tracos, i_tr, vertices, i_v = pt.montar(lote, self.origem, self.medidas)
        if not lote.donos:
            return tracos, np.zeros(0, np.int64), vertices, np.zeros(0, np.int64)
        donos = np.asarray(lote.donos, dtype=np.int64)
        chave = self.chave
        z = np.fromiter((self._profundidade(chave.get(c, 0.0)) for c in lote.donos), np.float32, len(donos))
        d_tr, d_v = donos[i_tr], donos[i_v]
        if len(tracos):
            tracos["par"][:, 3] = z[i_tr]
        if len(vertices):
            vertices["z"] = z[i_v]
        self._caixas_dos(tracos, d_tr, vertices, d_v)
        return tracos, d_tr, vertices, d_v

    def _caixas_dos(self, tracos, d_tr, vertices, d_v) -> None:
        ox, oy = self.origem
        partes = []
        if len(tracos):
            p0, p1 = tracos["p0"], tracos["p1"]
            partes.append((d_tr, np.minimum(p0[:, 0], p1[:, 0]), np.minimum(p0[:, 1], p1[:, 1]),
                           np.maximum(p0[:, 0], p1[:, 0]), np.maximum(p0[:, 1], p1[:, 1])))
        if len(vertices):
            p = vertices["p"]
            partes.append((d_v, p[:, 0], p[:, 1], p[:, 0], p[:, 1]))
        if not partes:
            return
        d = np.concatenate([q[0] for q in partes])
        cols = [np.concatenate([q[i] for q in partes]) for i in range(1, 5)]
        ordem = np.argsort(d, kind="stable")
        d = d[ordem]
        inicios = np.flatnonzero(np.r_[True, d[1:] != d[:-1]])
        x0 = np.minimum.reduceat(cols[0][ordem], inicios) + ox
        y0 = np.minimum.reduceat(cols[1][ordem], inicios) + oy
        x1 = np.maximum.reduceat(cols[2][ordem], inicios) + ox
        y1 = np.maximum.reduceat(cols[3][ordem], inicios) + oy
        for c, a, b, cc, dd in zip(d[inicios].tolist(), x0.tolist(), y0.tolist(), x1.tolist(), y1.tolist()):
            self.caixa[c] = (a, b, cc, dd)
        self._caixas_sujas = True

    @staticmethod
    def _ordenados(tr, dono):
        if not len(tr):
            return tr, dono
        o = np.argsort(-tr["par"][:, 3], kind="stable")
        return tr[o], dono[o]

    @staticmethod
    def _ordenados_tri(vs, dono):
        if not len(vs):
            return vs, dono
        tri = vs.reshape(-1, 3)
        o = np.argsort(-tri["z"][:, 0], kind="stable")
        return tri[o].reshape(-1), dono.reshape(-1, 3)[o].reshape(-1)

    # --- antes de cada quadro: só o que mudou -----------------------------------------------------------------------
    def _refazer_por(self, quantos: int) -> bool:
        self.medidas["refazer_tudo_por"] = quantos
        self.refazer_tudo()
        return False

    def atualizar(self) -> bool:
        """Confere o que mudou e refaz só esses itens. Devolve se os buffers mudaram."""
        if not self.pronta or not (self.pendentes or self.tirados or self.novos):
            return False
        t0 = time.perf_counter()
        regioes = _regioes_unicas(self.pendentes)
        havia_regioes = bool(len(regioes))
        self.pendentes = []
        tirados, self.tirados = self.tirados, set()
        novos, self.novos = self.novos, []
        self.medidas["regioes"] = len(regioes)
        if self._caixas_sujas:
            self._chaves_arr = np.fromiter(self.caixa.keys(), np.int64, len(self.caixa))
            self._caixas_arr = np.asarray(list(self.caixa.values()), np.float64).reshape(-1, 4)
            self._caixas_sujas = False
        cx, chaves_arr = self._caixas_arr, self._chaves_arr
        candidatos: dict[int, object] = {}
        # 1) os itens postos na cena desde o último quadro (CenaPlanta.addItem, com os filhos)
        pilha = list(novos)
        while pilha:
            item = pilha.pop()
            if shiboken6.isValid(item) and item.scene() is self.cena:
                candidatos[id(item)] = item
                pilha.extend(item.childItems())
        # 2) cada região que o Qt mandou é a caixa de um item sujo (QGraphicsScenePrivate::processDirtyItemsRecursive,
        # ramo de compatibilidade). Os itens guardados com a caixa dentro da região e de tamanho parecido explicam a
        # região sem perguntar à cena (cada `items(região)` chama em Python a caixa de centenas de itens perto); a
        # região que nenhum explica (item que mudou de lugar sem sair da cena) vai para a consulta exata.
        limite = max(400, (4 * len(self.itens)) // 5)
        if len(candidatos) + len(tirados) > limite:     # a planta refez quase tudo: nem vale explicar as regiões
            return self._refazer_por(len(candidatos) + len(tirados))
        postos = set(candidatos)
        caixas_novos = np.array([(r.left(), r.top(), r.right(), r.bottom()) for r in
                                 (it.sceneBoundingRect() for it in candidatos.values())], np.float64).reshape(-1, 4)
        # a região de um item posto agora é a caixa dele na cena (a mesma conta do Qt): sai pela igualdade, sem busca
        if len(regioes) and len(caixas_novos):
            r = np.asarray(regioes, np.float64)
            conhecidas = set(map(tuple, np.round(caixas_novos, 5).tolist()))
            regioes = [reg for reg, k in zip(regioes, map(tuple, np.round(r, 5).tolist())) if k not in conhecidas]
        # a região de um item guardado que mudou no lugar (caneta da seleção, tracejado do zoom) é a caixa dele
        if regioes and self.por_caixa_qt:
            resto = []
            por_caixa = self.por_caixa_qt
            for reg, k in zip(regioes, map(tuple, np.round(np.asarray(regioes, np.float64), 4).tolist())):
                quem = por_caixa.get(k)
                if quem is None:
                    resto.append(reg)
                    continue
                for c in quem:
                    g = self.itens.get(c)
                    if g is not None and shiboken6.isValid(g[0]) and g[0].scene() is self.cena:
                        candidatos[c] = g[0]
            regioes = resto
        self.medidas["regioes_buscadas"] = len(regioes)
        guardadas = _IndiceCaixas(cx)
        postas = _IndiceCaixas(caixas_novos)
        modo = Qt.ItemSelectionMode.IntersectsItemBoundingRect
        exatas = 0
        for x0, y0, x1, y1 in regioes:
            f = 1e-4 * max(x1 - x0, y1 - y0) + 1e-6
            minima = 0.25 * max((x1 - x0) * (y1 - y0), 1e-12)
            if len(postas.dentro(x0 - f, y0 - f, x1 + f, y1 + f, minima)):
                continue                          # a região é de um item posto agora (já é candidato)
            dentro = guardadas.dentro(x0 - f, y0 - f, x1 + f, y1 + f, 0.0)
            if len(dentro) and (guardadas.area[dentro] >= minima).any():
                for c in chaves_arr[dentro].tolist():
                    g = self.itens.get(c)
                    if g is not None and shiboken6.isValid(g[0]) and g[0].scene() is self.cena:
                        candidatos[c] = g[0]
                continue
            exatas += 1
            if exatas > EXATAS_MAX or len(candidatos) > limite:
                # cada consulta exata chama a caixa Python de centenas de itens: muitas = mudança grande
                self.medidas["regioes_exatas"] = exatas
                return self._refazer_por(len(candidatos))
            lista = self.cena.items(QRectF(x0 - f, y0 - f, x1 - x0 + 2 * f, y1 - y0 + 2 * f), modo,
                                    Qt.SortOrder.AscendingOrder)
            for item in lista:
                candidatos[id(item)] = item
        self.medidas["regioes_exatas"] = exatas
        self.medidas["candidatos"] = len(candidatos)
        if len(candidatos) > limite:                  # troca de pavimento, redesenho inteiro
            return self._refazer_por(len(candidatos))
        if havia_regioes:                             # os escondidos podem ter aparecido (ver `escondidos`)
            for c in self.escondidos:
                g = self.itens.get(c)
                if g is not None and shiboken6.isValid(g[0]) and g[0].scene() is self.cena:
                    candidatos.setdefault(c, g[0])
        # itens tirados pela CenaPlanta (anotados) e os guardados perto das regiões que saíram da cena
        sumidos = [c for c in tirados if c in self.itens and c not in candidatos
                   and (not shiboken6.isValid(self.itens[c][0]) or self.itens[c][0].scene() is not self.cena)]
        ja = set(sumidos)
        for c in list(candidatos):                    # apagados no meio do caminho
            if not shiboken6.isValid(candidatos[c]):
                del candidatos[c]
                if c in self.itens and c not in ja:
                    sumidos.append(c)
        t_reg = time.perf_counter()
        # assinatura de agora × a guardada; os mudados vão para um lote só
        lote = pt.novo_lote()
        mudados, sem_chave = [], set()
        repostos = 0
        so_traco: dict = {}
        for c, item in candidatos.items():
            g = self.itens.get(c)
            igual_antes = g[2] if g is not None and g[0] is item else None
            tipo, assinatura = pt.ler_item(lote, item, c, igual_antes, so_traco)
            if c in so_traco:                   # só a caneta mudou: os registros ficam, com os campos novos
                self.itens[c] = [item, tipo, assinatura]
                if c in postos:
                    sem_chave.add(c)
                continue
            if igual_antes is not None and assinatura == igual_antes:
                # posto de novo na cena com o desenho igual (cargas guardadas da M3, cotas iguais da MS.2): o Qt o
                # pôs no topo da faixa de Z dele, então só a posição de empilhamento muda (os registros ficam)
                if c in postos:
                    sem_chave.add(c)
                    repostos += 1
                continue
            if _DEPURAR:
                if g is None:
                    motivo = ("novo", type(item).__name__, item.data(1))
                elif g[0] is not item:
                    motivo = ("outro objeto", type(item).__name__)
                else:
                    motivo = ("mudou", type(item).__name__, item.data(1),
                              tuple(i for i, (x, y) in enumerate(zip(assinatura, g[2])) if x != y))
                self.motivos[motivo] = self.motivos.get(motivo, 0) + 1
            if g is None or g[0] is not item or assinatura[1] != g[2][1] or c in postos:
                sem_chave.add(c)
            self.itens[c] = [item, tipo, assinatura]
            mudados.append(c)
        for c in candidatos:
            g = self.itens.get(c)
            if g is not None and g[1] == pt.NADA:
                self.escondidos.add(c)
            else:
                self.escondidos.discard(c)
        for c in sumidos:
            self.escondidos.discard(c)
            self.itens.pop(c, None)
            self.chave.pop(c, None)
            self.caixa.pop(c, None)
            self._tirar_caixa_qt(c)
        for c in (*mudados, *so_traco, *postos):           # a caixa na cena pode ter mudado
            g = self.itens.get(c)
            if g is not None and g[1] != pt.NADA and shiboken6.isValid(g[0]):
                self._por_caixa_qt(c, _chave_do_item(g[0]))
            else:
                self._tirar_caixa_qt(c)
        self.medidas["repostos_iguais"] = repostos
        self.medidas["so_caneta"] = len(so_traco)
        if so_traco:
            self._trocar_canetas(so_traco)
        if not mudados and not sumidos:
            if sem_chave:                       # só a ordem mudou
                self._rechavear()
            if sem_chave or so_traco:
                self.versao += 1
            self.medidas["atualizar_ms"] = (time.perf_counter() - t0) * 1000
            self.medidas["itens_refeitos"] = 0
            return bool(sem_chave or so_traco)

        t_ler = time.perf_counter()
        fora = np.asarray(mudados + sumidos, dtype=np.int64)
        for c in mudados:
            self.caixa.pop(c, None)
        tr, d_tr, vs, d_v = self._registros(lote)
        if sem_chave:
            # a ordem sai de novo do Qt e os registros são todos reordenados: os novos só entram no fim
            self.tracos, self.dono_tr = self._trocar(self.tracos, self.dono_tr, fora, tr, d_tr, False, False)
            self.vertices, self.dono_v = self._trocar(self.vertices, self.dono_v, fora, vs, d_v, True, False)
        else:
            self.tracos, self.dono_tr = self._trocar(self.tracos, self.dono_tr, fora, tr, d_tr, False)
            self.vertices, self.dono_v = self._trocar(self.vertices, self.dono_v, fora, vs, d_v, True)
        t_troca = time.perf_counter()
        if sem_chave:
            self._rechavear()
        t_chave = time.perf_counter()
        self._caixas_sujas = True
        self.sobrepostos = sorted((self.itens[c][0] for c in self.itens if self.itens[c][1] == pt.QT
                                   and shiboken6.isValid(self.itens[c][0])
                                   and self.itens[c][0].scene() is self.cena),
                                  key=lambda it: self.chave.get(id(it), 0.0))
        self.versao += 1
        self.medidas["atualizar_ms"] = (time.perf_counter() - t0) * 1000
        self.medidas["itens_refeitos"] = len(mudados) + len(sumidos)
        self.medidas["fase_regioes_ms"] = (t_reg - t0) * 1000
        self.medidas["fase_ler_ms"] = (t_ler - t_reg) * 1000
        self.medidas["fase_trocar_ms"] = (t_troca - t_ler) * 1000
        self.medidas["fase_ordem_ms"] = (t_chave - t_troca) * 1000
        self.medidas["registros_enviados"] = len(self.tracos) + len(self.vertices)
        return True

    def _por_caixa_qt(self, c: int, k: tuple) -> None:
        antiga = self.caixa_qt.get(c)
        if antiga == k:
            return
        if antiga is not None:
            self._tirar_caixa_qt(c)
        self.caixa_qt[c] = k
        self.por_caixa_qt.setdefault(k, set()).add(c)

    def _tirar_caixa_qt(self, c: int) -> None:
        k = self.caixa_qt.pop(c, None)
        if k is not None:
            quem = self.por_caixa_qt.get(k)
            if quem is not None:
                quem.discard(c)
                if not quem:
                    del self.por_caixa_qt[k]

    def _trocar_canetas(self, so_traco: dict) -> None:
        """Troca cor, espessura, sinais e tracejado nos registros de traço dos itens que só mudaram a caneta."""
        if not len(self.tracos):
            return
        donos = np.fromiter(so_traco.keys(), np.int64, len(so_traco))
        ordem = np.argsort(donos)
        donos = donos[ordem]
        cores, esp, sinais, tracejado = pt.campos_do_traco([so_traco[c] for c in donos.tolist()])
        pos = np.clip(np.searchsorted(donos, self.dono_tr), 0, len(donos) - 1)
        quais = np.flatnonzero(donos[pos] == self.dono_tr)
        if not len(quais):
            return
        k = pos[quais]
        tr = self.tracos
        tr["cor"][quais] = cores[k]
        tr["par"][quais, 0] = esp[k]
        tr["par"][quais, 1] = sinais[k]
        tr["tr0"][quais] = tracejado[k, :4]
        tr["tr1"][quais] = tracejado[k, 4:]

    def _rechavear(self) -> None:
        """Itens novos ou repostos: as posições de empilhamento de todos saem de novo da ordem do Qt (uma consulta
        sem região: o Qt só ordena, sem pedir a caixa de ninguém) e as profundidades dos registros são refeitas.
        Pôr os novos entre os vizinhos de cada região errava quando o Qt mudava a ordem de itens que não mudaram
        (item tirado e reposto, `stackBefore`), achado pelo oráculo do teste."""
        todos = self.cena.items(Qt.SortOrder.AscendingOrder)
        n = len(todos)
        self.k_total = 4.0 * n + 2.0
        ids = np.fromiter(map(id, todos), np.int64, n)
        chaves = n + 2.0 * np.arange(n)
        self.chave = dict(zip(ids.tolist(), chaves.tolist()))
        ordem = np.argsort(ids, kind="stable")
        ids_o, chaves_o = ids[ordem], chaves[ordem]

        def profundidade(donos):
            pos = np.clip(np.searchsorted(ids_o, donos), 0, max(n - 1, 0))
            achou = ids_o[pos] == donos if n else np.zeros(len(donos), bool)
            k = np.where(achou, chaves_o[pos] if n else 0.0, 0.0)
            return (1.0 - 2.0 * (k + 1.0) / (self.k_total + 2.0)).astype(np.float32)
        if len(self.tracos):
            self.tracos["par"][:, 3] = profundidade(self.dono_tr)
            self.tracos, self.dono_tr = self._ordenados(self.tracos, self.dono_tr)
        if len(self.vertices):
            self.vertices["z"] = profundidade(self.dono_v)
            self.vertices, self.dono_v = self._ordenados_tri(self.vertices, self.dono_v)

    @staticmethod
    def _trocar(base, dono, fora, novos, d_novos, triangulos: bool, no_lugar: bool = True):
        """Tira os registros dos itens em `fora` e põe os `novos` no lugar pela profundidade (busca binária) ou,
        sem `no_lugar` (quem chama reordena tudo depois), no fim."""
        if len(base) and len(fora):
            if triangulos:
                manter = ~np.isin(dono.reshape(-1, 3)[:, 0], fora)
                base = base.reshape(-1, 3)[manter].reshape(-1)
                dono = dono.reshape(-1, 3)[manter].reshape(-1)
            else:
                manter = ~np.isin(dono, fora)
                base, dono = base[manter], dono[manter]
        if not len(novos):
            return base, dono
        if not no_lugar:
            return np.concatenate((base, novos)), np.concatenate((dono, d_novos))
        if triangulos:
            nt = novos.reshape(-1, 3)
            o = np.argsort(-nt["z"][:, 0], kind="stable")
            nt, dn = nt[o], d_novos.reshape(-1, 3)[o]
            zb = -base.reshape(-1, 3)["z"][:, 0] if len(base) else np.zeros(0, np.float32)
            onde = np.searchsorted(zb, -nt["z"][:, 0], side="right")
            b3 = np.insert(base.reshape(-1, 3), onde, nt, axis=0)
            d3 = np.insert(dono.reshape(-1, 3), onde, dn, axis=0)
            return b3.reshape(-1), d3.reshape(-1)
        o = np.argsort(-novos["par"][:, 3], kind="stable")
        novos, d_novos = novos[o], d_novos[o]
        zb = -base["par"][:, 3] if len(base) else np.zeros(0, np.float32)
        onde = np.searchsorted(zb, -novos["par"][:, 3], side="right")
        return np.insert(base, onde, novos), np.insert(dono, onde, d_novos)


_DEPURAR = bool(os.environ.get("ESTRUCTO_PLACA_DEPURAR"))


class _IndiceCaixas:
    """Caixas (x0, y0, x1, y1) ordenadas por x0, para achar as que cabem numa região sem varrer todas."""

    def __init__(self, caixas: np.ndarray) -> None:
        self.ordem = np.argsort(caixas[:, 0], kind="stable") if len(caixas) else np.zeros(0, np.int64)
        self.c = caixas[self.ordem] if len(caixas) else caixas
        self.x0 = self.c[:, 0] if len(caixas) else np.zeros(0)
        self.area = np.zeros(len(caixas))
        if len(caixas):
            self.area[self.ordem] = (self.c[:, 2] - self.c[:, 0]) * (self.c[:, 3] - self.c[:, 1])

    def dentro(self, x0, y0, x1, y1, area_minima: float) -> np.ndarray:
        """Índices (na ordem original) das caixas inteiras dentro do retângulo e com pelo menos `area_minima`."""
        i0, i1 = np.searchsorted(self.x0, x0, "left"), np.searchsorted(self.x0, x1, "right")
        if i0 >= i1:
            return np.zeros(0, np.int64)
        c = self.c[i0:i1]
        ok = (c[:, 2] <= x1) & (c[:, 1] >= y0) & (c[:, 3] <= y1)
        if area_minima > 0:
            ok &= (c[:, 2] - c[:, 0]) * (c[:, 3] - c[:, 1]) >= area_minima
        return self.ordem[i0:i1][ok]


def _chave_da_caixa(x0: float, y0: float, x1: float, y1: float) -> tuple:
    """A caixa arredondada a 0,1 mm, com o mesmo alargamento que o Qt dá à caixa de largura ou altura nula ao avisar
    (`_q_adjustRect`): a região que o Qt manda por um item sujo é a caixa dele na cena."""
    if x1 == x0:
        x0, x1 = x0 - 1e-5, x1 + 1e-5
    if y1 == y0:
        y0, y1 = y0 - 1e-5, y1 + 1e-5
    return (round(x0, 4), round(y0, 4), round(x1, 4), round(y1, 4))


def _chave_do_item(item) -> tuple:
    r = item.sceneBoundingRect()
    return _chave_da_caixa(r.left(), r.top(), r.right(), r.bottom())


def _regioes_unicas(regioes: list) -> list:
    """(x0, y0, x1, y1) de cada região, sem as repetidas (o Qt manda uma por item sujo)."""
    return sorted({(r.left(), r.top(), r.right(), r.bottom()) for r in regioes})


class DesenhadorPlaca:
    """Programas e buffers da placa (OpenGL 3.3). Desenha dentro do `beginNativePainting` do QPainter da vista."""

    def __init__(self) -> None:
        self.pronto = False
        self.versao = -1
        self.serie = 0                      # a `CenaNaPlaca.serie` dos buffers enviados
        self.n_tracos = 0
        self.n_vertices = 0
        self.n_opacos = 0
        self._ctx = None
        self._relogio = None
        self.gpu_ms: float | None = None        # tempo da placa no quadro anterior (consulta de tempo, sem glFinish)
        self.bytes_enviados = 0
        # (x, y) da vista na janela e (largura, altura) da janela, em pixels do aparelho: o Qt pinta a caneta fina
        # na imagem da janela inteira e recorta a linha pelos limites dela (o tracejado começa no recorte)
        self.janela: tuple[float, float, float, float] | None = None
        self.chamadas = 0                       # chamadas de desenho no último quadro
        self.contextos_perdidos = 0

    def _perdeu_contexto(self) -> None:
        """O contexto vai embora (a janela mudou de tela, foi reconstruída, o driver reiniciou): solta tudo; o
        próximo quadro cria de novo e manda os buffers outra vez."""
        if not self.pronto:
            return
        for obj in (self.b_t, self.b_f, self.vao_t, self.vao_f, self._relogio):
            try:
                if obj is not None and shiboken6.isValid(obj):
                    obj.destroy()
            except RuntimeError:            # o Qt já levou junto com o contexto (fim do programa)
                pass
        self.p_traco = self.p_fundo = self._relogio = None
        self.pronto = False
        self.versao = -1
        self._ctx = None
        self.contextos_perdidos += 1

    def _iniciar(self) -> None:
        self._ctx = QOpenGLContext.currentContext()
        self._ctx.aboutToBeDestroyed.connect(self._perdeu_contexto)
        self.p_traco = QOpenGLShaderProgram()
        self.p_traco.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Vertex, _VS_TRACO)
        self.p_traco.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Fragment, _FS_TRACO)
        if not self.p_traco.link():
            raise RuntimeError("placa: traços " + self.p_traco.log())
        self.p_fundo = QOpenGLShaderProgram()
        self.p_fundo.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Vertex, _VS_FUNDO)
        self.p_fundo.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Fragment, _FS_FUNDO)
        if not self.p_fundo.link():
            raise RuntimeError("placa: preenchimentos " + self.p_fundo.log())
        self.vao_t = QOpenGLVertexArrayObject()
        self.vao_t.create()
        self.vao_f = QOpenGLVertexArrayObject()
        self.vao_f.create()
        self.b_t = QOpenGLBuffer(QOpenGLBuffer.Type.VertexBuffer)
        self.b_t.create()
        self.b_f = QOpenGLBuffer(QOpenGLBuffer.Type.VertexBuffer)
        self.b_f.create()
        self._relogio = QOpenGLTimerQuery()
        if not self._relogio.create():
            self._relogio = None
        self._relogio_ativo = False
        self.pronto = True

    def enviar(self, cena: CenaNaPlaca) -> None:
        ex = QOpenGLContext.currentContext().extraFunctions()
        tr, vs = cena.tracos, cena.vertices
        # preenchimentos: opacos primeiro, transparentes depois (sem gravar profundidade)
        if len(vs):
            tri = vs.reshape(-1, 3)
            opaco = tri["cor"][:, 0, 3] == 255
            vs = np.concatenate((tri[opaco].reshape(-1), tri[~opaco].reshape(-1)))
            self.n_opacos = int(opaco.sum()) * 3
        self.n_tracos, self.n_vertices = len(tr), len(vs)
        g = TRACO_CAMPOS
        self.vao_t.bind()
        self.b_t.bind()
        dados = np.ascontiguousarray(tr).tobytes() or b"\0" * pt.TRACO.itemsize
        self.b_t.allocate(dados, len(dados))
        self.bytes_enviados = len(dados)
        for loc, (tipo, desl, n) in enumerate(g):
            self.p_traco.enableAttributeArray(loc)
            self.p_traco.setAttributeBuffer(loc, tipo, desl, n, pt.TRACO.itemsize)
            ex.glVertexAttribDivisor(loc, 1)
        self.b_t.release()
        self.vao_t.release()
        self.vao_f.bind()
        self.b_f.bind()
        dados = np.ascontiguousarray(vs).tobytes() or b"\0" * pt.VERTICE.itemsize
        self.b_f.allocate(dados, len(dados))
        self.bytes_enviados += len(dados)
        for loc, (tipo, desl, n) in enumerate(VERTICE_CAMPOS):
            self.p_fundo.enableAttributeArray(loc)
            self.p_fundo.setAttributeBuffer(loc, tipo, desl, n, pt.VERTICE.itemsize)
        self.b_f.release()
        self.vao_f.release()
        self.versao = cena.versao
        self.serie = cena.serie

    def desenhar(self, cena: CenaNaPlaca, transformacao, largura: int, altura: int, dpr: float) -> None:
        ctx = QOpenGLContext.currentContext()
        f = ctx.functions()
        ex = ctx.extraFunctions()
        if self.pronto and ctx is not self._ctx:
            self._perdeu_contexto()
        if not self.pronto:
            self._iniciar()
        if self.versao != cena.versao or self.serie != cena.serie:     # outra cena com a mesma versão também
            self.enviar(cena)
        else:
            self.bytes_enviados = 0
        relogio = self._relogio
        if relogio is not None:
            if self._relogio_ativo and relogio.isResultAvailable():
                self.gpu_ms = relogio.waitForResult() / 1e6
                self._relogio_ativo = False
            if not self._relogio_ativo:
                relogio.begin()
        self.chamadas = 0
        t = transformacao
        ox, oy = cena.origem          # os vértices estão relativos à origem da cena (float32 sem perder precisão)
        dx = t.m11() * ox + t.m21() * oy + t.m31()
        dy = t.m12() * ox + t.m22() * oy + t.m32()
        escala = abs(t.m11() * t.m22() - t.m12() * t.m21()) ** 0.5 * dpr
        # linha a linha: x' = m11·x + m21·y + dx; y' = m12·x + m22·y + dy (QTransform), em pixels do aparelho
        u_t = [t.m11() * dpr, t.m21() * dpr, dx * dpr, t.m12() * dpr, t.m22() * dpr, dy * dpr, 0.0, 0.0, 1.0]
        tam = (largura * dpr, altura * dpr)
        f.glViewport(0, 0, int(round(tam[0])), int(round(tam[1])))
        f.glEnable(0x0B71)                  # GL_DEPTH_TEST
        f.glDepthFunc(0x0203)               # GL_LEQUAL
        f.glDepthMask(True)
        f.glClearDepthf(1.0)
        f.glClear(0x0100)                   # GL_DEPTH_BUFFER_BIT
        f.glEnable(0x0BE2)                  # GL_BLEND
        f.glBlendFunc(0x0302, 0x0303)       # SRC_ALPHA, ONE_MINUS_SRC_ALPHA
        f.glDisable(0x0B44)                 # GL_CULL_FACE
        f.glDisable(0x0B90)                 # GL_STENCIL_TEST
        f.glDisable(0x0C11)                 # GL_SCISSOR_TEST
        # 1) preenchimentos opacos
        self.p_fundo.bind()
        self._uniformes(self.p_fundo, u_t, tam, escala, dpr)
        self.vao_f.bind()
        if self.n_opacos:
            f.glDrawArrays(0x0004, 0, self.n_opacos)
            self.chamadas += 1
        self.vao_f.release()
        self.p_fundo.release()
        # 2) traços (instâncias de 6 vértices)
        self.p_traco.bind()
        janela = self.janela or (0.0, 0.0, tam[0], tam[1])
        self._uniformes(self.p_traco, u_t, tam, escala, dpr, janela)
        self.vao_t.bind()
        if self.n_tracos:
            ex.glDrawArraysInstanced(0x0004, 0, 6, self.n_tracos)
            self.chamadas += 1
        self.vao_t.release()
        self.p_traco.release()
        # 3) preenchimentos transparentes, sem gravar profundidade
        if self.n_vertices > self.n_opacos:
            f.glDepthMask(False)
            self.p_fundo.bind()
            self._uniformes(self.p_fundo, u_t, tam, escala, dpr)
            self.vao_f.bind()
            f.glDrawArrays(0x0004, self.n_opacos, self.n_vertices - self.n_opacos)
            self.chamadas += 1
            self.vao_f.release()
            self.p_fundo.release()
            f.glDepthMask(True)
        f.glDisable(0x0B71)
        # IU.F77: com o VAO 0 de volta, o divisor das instâncias volta a 0 nos atributos dos traços. É estado do VAO
        # no OpenGL 3.3, mas há drivers que o deixam valer para o VAO 0, onde o QPainter da vista desenha (fundo,
        # grade, marcadores, camada): com divisor 1 lá, tudo o que o Qt pinta sumiria do quadro.
        if _LIGADO["divisor"] and ctx.format().profile() != QSurfaceFormat.OpenGLContextProfile.CoreProfile:
            for loc in range(len(TRACO_CAMPOS)):
                ex.glVertexAttribDivisor(loc, 0)
        if relogio is not None and not self._relogio_ativo:
            relogio.end()
            self._relogio_ativo = True
        if MEDIR:
            f.glFinish()                    # medição: espera a placa terminar (tools/medir_planta_placa.py)

    @staticmethod
    def _uniformes(prog, u_t, tam, escala, dpr, janela=None) -> None:
        from PySide6.QtGui import QMatrix3x3, QVector2D, QVector4D
        prog.setUniformValue("u_T", QMatrix3x3(u_t))
        if janela is not None:
            prog.setUniformValue("u_janela", QVector4D(*janela))
            prog.setUniformValue1f("u_tracejado_qt", 1.0 if _LIGADO["tracejado"] else 0.0)
        prog.setUniformValue("u_tam", QVector2D(*tam))
        prog.setUniformValue1f("u_escala", float(escala))
        prog.setUniformValue1f("u_dpr", float(dpr))


GL_FLOAT, GL_UBYTE = 0x1406, 0x1401
TRACO_CAMPOS = [(GL_FLOAT, pt.TRACO.fields["p0"][1], 2), (GL_FLOAT, pt.TRACO.fields["p1"][1], 2),
                (GL_UBYTE, pt.TRACO.fields["cor"][1], 4), (GL_FLOAT, pt.TRACO.fields["par"][1], 4),
                (GL_FLOAT, pt.TRACO.fields["tr0"][1], 4), (GL_FLOAT, pt.TRACO.fields["tr1"][1], 4),
                (GL_FLOAT, pt.TRACO.fields["qm"][1], 4)]
VERTICE_CAMPOS = [(GL_FLOAT, pt.VERTICE.fields["p"][1], 2), (GL_FLOAT, pt.VERTICE.fields["z"][1], 1),
                  (GL_FLOAT, pt.VERTICE.fields["padrao"][1], 1), (GL_UBYTE, pt.VERTICE.fields["cor"][1], 4)]


def viewport_da_placa() -> QOpenGLWidget:
    w = QOpenGLWidget()
    fmt = QSurfaceFormat()
    fmt.setVersion(3, 3)
    fmt.setProfile(PERFIL)
    fmt.setSamples(AMOSTRAS)
    fmt.setDepthBufferSize(24)
    fmt.setStencilBufferSize(8)
    w.setFormat(fmt)
    return w


class PintorPlaca:
    """Liga a placa a um `QGraphicsView`: troca o viewport e pinta pela placa no `paintEvent` da vista."""

    def __init__(self, vista) -> None:
        self.vista = vista
        self.cena_placa: CenaNaPlaca | None = None
        self.desenhador = DesenhadorPlaca()
        self.medidas: dict[str, float] = {}
        self.falhou: str | None = None          # erro da placa: daí em diante o Qt desenha
        self.diag: dict = {}                    # só com ESTRUCTO_PLACA_DIAG (ver `_ler_memoria_da_placa`)
        self.diag_ligado = DIAG                 # o medidor liga só nos quadros das capturas
        rastrear = vista.viewport().hasMouseTracking()
        vista.setViewport(viewport_da_placa())
        # 13/12/2026 (Rodrigo: «a pré-seleção e o Mover não seguem o cursor»): a vista nova nasce sem rastrear o mouse;
        # sem isso o movimento sem botão não chega à planta (brilho, Mover flutuante, marcador do snap)
        vista.viewport().setMouseTracking(rastrear)
        # IU.F77: o QGraphicsView liga o preenchimento automático da vista; na janela da placa, cada QPainter novo
        # (o da camada, depois do paintEvent do Qt enquanto a placa monta) preenchia a vista com a cor da paleta e a
        # tela ficava branca. O fundo é sempre pintado pelo drawBackground (Qt ou placa).
        if _LIGADO["fundo"]:
            vista.viewport().setAutoFillBackground(False)
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.soltar)
        vista.setViewportUpdateMode(vista.ViewportUpdateMode.FullViewportUpdate)

    def soltar(self) -> None:
        if self.cena_placa is not None:
            self.cena_placa.soltar()

    def _cena(self):
        cena = self.vista.scene()
        if self.cena_placa is None or self.cena_placa.cena is not cena:
            if self.cena_placa is not None:
                self.cena_placa.soltar()
            self.cena_placa = CenaNaPlaca(cena)
            self.cena_placa.ao_mudar = self.vista.viewport().update
        return self.cena_placa

    def _montar_depois(self) -> None:
        """Uma fatia da montagem no tempo ocioso; ao terminar, a placa assume o quadro seguinte."""
        self._agendado = False
        cp = self.cena_placa
        if cp is None or cp.pronta or not shiboken6.isValid(self.vista):
            return
        if cp.montar_um_pouco():
            self.vista.viewport().update()
        else:
            self._agendar()

    def _agendar(self) -> None:
        if not getattr(self, "_agendado", False):
            self._agendado = True
            QTimer.singleShot(0, self._montar_depois)

    def _pintar_camada(self, pintor: QPainter) -> None:
        """A camada transitória da M1a (`canvas.camada`) por cima da planta, na tela inteira (a placa refaz o quadro
        inteiro a cada pintura)."""
        pintar = getattr(self.vista, "_pintar_camada", None)
        if pintar is not None:
            # 13/12/2026 (Rodrigo: «a caixa de seleção só aparece no primeiro quadrante a partir da origem»): o recorte
            # da camada é em pixels da tela; com a transformação da cena ainda no pintor, ele virava o retângulo
            # (0, 0)–(largura, altura) em METROS da cena, e a camada só aparecia em x > 0, y > 0
            pintor.save()
            pintor.resetTransform()
            pintar(pintor, QRegion(self.vista.viewport().rect()))
            pintor.restore()

    def _qt_e_camada(self, evento) -> None:
        """O Qt pinta a cena (montando, mudança grande, placa com erro) e a camada vai por cima."""
        vista = self.vista
        QGraphicsView.paintEvent(vista, evento)
        camada = getattr(vista, "camada", None)
        if camada is not None and camada.items():
            p = QPainter(vista.viewport())
            self._pintar_camada(p)
            p.end()

    def _ler_memoria(self, p: QPainter, nome: str) -> None:
        _ler_memoria_da_placa(self, p, nome)

    def pintar(self, evento) -> None:
        t0 = time.perf_counter()
        vista = self.vista
        vp = vista.viewport()
        if self.falhou:
            self._qt_e_camada(evento)
            return
        cp = self._cena()
        if not cp.pronta:                    # montando (troca de pavimento): o Qt pinta como hoje
            self._qt_e_camada(evento)
            self._agendar()
            self.medidas = {"qt_ms": (time.perf_counter() - t0) * 1000}
            return
        cp.atualizar()
        if not cp.pronta:                    # a mudança era grande: monta de novo em fatias
            self._qt_e_camada(evento)
            self._agendar()
            return
        t1 = time.perf_counter()
        p = QPainter(vp)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        vt = vista.viewportTransform()
        retangulo = vista.mapToScene(vp.rect()).boundingRect()
        p.setWorldTransform(vt)
        vista.drawBackground(p, retangulo)
        p.resetTransform()
        topo = vp.window()
        dpr = vp.devicePixelRatioF()
        o = vp.mapTo(topo, vp.rect().topLeft())
        self.desenhador.janela = (o.x() * dpr, o.y() * dpr, topo.width() * dpr, topo.height() * dpr)
        if self.diag_ligado:
            self._ler_memoria(p, "fundo")
        p.beginNativePainting()
        try:
            self.desenhador.desenhar(cp, vt, vp.width(), vp.height(), vp.devicePixelRatioF())
        except Exception as erro:       # noqa: BLE001 (driver sem algo do 3.3: o Qt volta a desenhar, sem travar)
            self.falhou = repr(erro)
            p.endNativePainting()
            p.end()
            self._qt_e_camada(evento)
            return
        p.endNativePainting()
        if self.diag_ligado:
            self._ler_memoria(p, "placa")
        t2 = time.perf_counter()
        opcao = QStyleOptionGraphicsItem()
        for item in cp.sobrepostos:
            if not shiboken6.isValid(item) or not item.isVisible() or item.scene() is not cp.cena:
                continue
            p.setTransform(item.deviceTransform(vt))
            p.setOpacity(item.effectiveOpacity())
            opcao.exposedRect = item.boundingRect()
            item.paint(p, opcao, vp)
        p.setOpacity(1.0)
        p.setWorldTransform(vt)
        vista.drawForeground(p, retangulo)
        t3 = time.perf_counter()
        self._pintar_camada(p)
        if self.diag_ligado:
            self._ler_memoria(p, "fim")
        p.end()
        t4 = time.perf_counter()
        self.medidas = {"atualizar_ms": (t1 - t0) * 1000, "placa_ms": (t2 - t1) * 1000,
                        "sobrepostos_ms": (t3 - t2) * 1000, "camada_ms": (t4 - t3) * 1000,
                        "total_ms": (t4 - t0) * 1000,
                        "tracos": float(len(cp.tracos)), "triangulos": float(len(cp.vertices) // 3),
                        "sobrepostos": float(len(cp.sobrepostos)),
                        "placa_gpu_ms_anterior": self.desenhador.gpu_ms if self.desenhador.gpu_ms is not None else -1.0,
                        "bytes_enviados": float(self.desenhador.bytes_enviados),
                        "chamadas": float(self.desenhador.chamadas)}
        evento.accept()


def _ler_memoria_da_placa(pintor: "PintorPlaca", p: QPainter, nome: str) -> None:
    """Copia o quadro que está na memória da placa (o buffer da vista, com amostragem múltipla) para uma imagem
    (`pintor.diag[nome]`) e anota o erro do OpenGL. Só com ESTRUCTO_PLACA_DIAG."""
    from PySide6.QtCore import QRect
    from PySide6.QtOpenGL import QOpenGLFramebufferObject
    vp = pintor.vista.viewport()
    dpr = vp.devicePixelRatioF()
    w, h = int(round(vp.width() * dpr)), int(round(vp.height() * dpr))
    p.beginNativePainting()
    try:
        f = QOpenGLContext.currentContext().functions()
        erro = f.glGetError()
        alvo = QOpenGLFramebufferObject(w, h)
        QOpenGLFramebufferObject.blitFramebuffer(alvo, QRect(0, 0, w, h), None, QRect(0, 0, w, h))
        pintor.diag[nome] = alvo.toImage()
        pintor.diag[nome + "_erro_gl"] = int(erro)
        pintor.diag[nome + "_erro_gl_depois"] = int(f.glGetError())
    except Exception as e:      # noqa: BLE001 (diagnóstico: não derruba o quadro)
        pintor.diag[nome + "_falha"] = repr(e)
    p.endNativePainting()


def ligar(vista) -> PintorPlaca | None:
    """Liga a placa na vista (um `CanvasDesenho2D`); o `paintEvent` da vista passa a chamar `PintorPlaca.pintar`.
    Sem OpenGL 3.3, não liga: a vista segue com o desenho do Qt."""
    if not disponivel():
        return None
    pintor = PintorPlaca(vista)
    vista._pintor_placa = pintor
    return pintor
