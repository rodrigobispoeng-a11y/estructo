## 14/12/2026 — GD.15 textos das lajes no núcleo Rust e típicos lidos uma vez

Meta do Eng. Rodrigo (cartão de 14/12/2026 13h10 UTC): «Gerar detalhamento» da OBRA-3 fora do render ≤ 20 s.
Liberação de 14/12/2026 14h24 UTC: «se preciso, pode migrar as contas para o rust de imediato, se representar ganho».

Medida na nuvem (4 núcleos), OBRA-3 importada e processada com o código desta fatia, sem render: 33 s = textos das lajes
15,7 + folhas 15,9 + resto. O pavimento mais lento dos textos (Cobertura, 11 s) segura a etapa; nele a matriz de cortes
dos textos (`laje_desenho._cortes_matriz`) era chamada 75 mil vezes com matrizes pequenas (~3 s em numpy). Nas folhas,
a biblioteca de típicos do escritório (cópia da padrão) e a padrão eram lidas uma de cada vez (~2,5 s cada, 24 MB).

O que mudou:
- `estructo_nucleo.cortes_matriz` (nucleo/src/textos.rs): o mesmo teste por par da referência (caixas envolventes e a
  reta do segmento nos quatro cantos), na mesma ordem de operações; `_cortes_matriz` o usa quando o núcleo existe e
  `_cortes_matriz_py` continua como referência e reserva. tests/test_gd15_cortes_rust.py compara as duas (densa,
  esparsa, contatos na borda, pontos, vazios, vistas não contíguas); entra no CI do núcleo.
- `detalhes_tipicos._abrir_para_leitura`: as leituras só para leitura (escritório e padrão) guardam a última pelo
  conteúdo do arquivo (tamanho e SHA-256); com os mesmos bytes, o mesmo objeto. A janela da biblioteca, que edita, lê
  com `abrir` como antes.

Resultado (OBRA-3): Cobertura 11,3 → 8,7 s, Superior 7,1 → 5,0 s, Hall 1,9 → 1,4 s, plantas iguais (comparadas sem os
ids); Gerar sem render 33 → 28 s (textos 11,5, folhas 15,5); as 37 folhas iguais às da main.

Medido e não adotado: ler as bibliotecas enquanto os processos refazem os textos (os processos já são o caminho
crítico na nuvem; o tempo só passou de uma etapa para a outra).

Próximo (GD.10): as folhas de fôrmas montadas enquanto os processos refazem os textos das lajes (a planta de fôrmas não
lê as plantas de lajes) e os cabos num processo; estimativa ~19 s.
