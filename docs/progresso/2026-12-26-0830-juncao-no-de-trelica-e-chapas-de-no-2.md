## 26/12/2026 — Junção do nó de treliça com as chapas de nó até a MET.22b10

Ramo `claude/juncao-no-de-trelica-e-chapas-de-no-2`: a junção anterior com os #2520, #2531, #2535, #2536 e #2546. Só resolve os conflitos.

- **Rasgos:** entram no corte único da barra (`_Montador._cortado`) e na chave que separa as marcas, também na das treliças. Só o tubo se rasga: a
  dupla cantoneira e os dois U soldados na chapa (MET.29k) não ganham rasgo.
- **Sólido do tubo rasgado:** usa a seção real da MET.33 e o giro da barra com desvio da MET.29h.
- **CORTE do tubo:** a parede vem da geometria real. O vazio pela espessura do catálogo fica só para o tubo que veio maciço de um arquivo.
- **Conferência:** nas folhas dos mesmos seis casos, os textos e as medidas são os do #2546, fora a área de pintura e a espessura 6,3 (antes 6,4) do
  enrijecedor. As vistas dos tubos ganham as linhas encobertas da parede de dentro, e os perfis I os raios, tudo da MET.33, já aprovada.
- **#2561 (MET.29l e 29i) também entra:** o único conflito era `aco/chapa_de_no.py`, igual ao do #2505; fica o da pilha das chapas, que contém tudo dele.
  As folhas do galpão com tubos não mudam, e o tubo da treliça ligado pela macro ganha os rasgos no 3D, no IFC e no CNC (MET.22b10).
