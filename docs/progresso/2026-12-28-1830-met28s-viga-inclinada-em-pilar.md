## 28/12/2026 — MET.28s: viga inclinada em pilar

- A viga inclinada que chega ao pilar, na mesa ou na alma, com chapa de topo ou soldada, calcula-se na calculadora de ligação e vai ao detalhe em DXF. Antes só a viga na alma de outra viga e o joelho de pórtico aceitavam a inclinação (D-4376).
- Nas «Ligações do projeto», a viga inclinada na alma do pilar deixa de aparecer como não tratada: recebe os esforços do pórtico nos eixos dela e vai ao 3D. Na mesa do pilar ela continua no joelho; a
  que chega à mesa fora do plano do pilar, que não é joelho, também se calcula, com o pilar a prumo.
- Vigas opostas na alma do pilar: a chapa de topo das duas pode começar pela viga menor, e nada passa sozinho à soldada. «Importar ligações» recusa duas chapas de topo separadas cujos parafusos se chocam, também de vigas niveladas.
- A biblioteca recusa o detalhe em que a porca bateria na mesa inclinada.
- Os enrijecedores do pilar ficam onde as mesas inclinadas encontram o pilar, no mesmo lugar em que a macro do 3D os põe. As filas de parafusos sugeridas livram a mesa inclinada.
- «Ajustar até passar» repete embaixo a fila de fora contando da mesa como ela está no corte a prumo.
- Testes: `tests/test_viga_inclinada_em_pilar_met28s.py`, com contas à mão a 7 em 24, equilíbrio de forças e momento, comparação com o joelho sem mísula, dois lados, 3D e tela. Capturas: `tools/bench/capturar_met28s.py`.
- Dependências: nenhuma nova.
- Ok visual do Eng. Rodrigo em 28/12/2026.
- Pendências: conferir o choque também entre chapa de topo de um lado da alma do pilar e outro tipo de ligação do outro, em ligações separadas; comparar um caso na alma do pilar com o CYPE Connect.
