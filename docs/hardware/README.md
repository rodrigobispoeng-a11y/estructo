# Hardware de referência

Um arquivo por máquina usada nos ensaios de desempenho (PLANEJAMENTO 1.2 e 14.4), gerado por
`tools/sistema.py`. O arquivo registra o sistema, o processador, os núcleos, a memória, as placas de
vídeo, as telas (resolução, escala e frequência) e as versões do Python e do Qt. Não registra o nome do
computador nem o do usuário.

Para gerar ou atualizar, na pasta do Estructo, com o ambiente `.venv` já criado:

```
.venv\Scripts\python tools\sistema.py --nome predator-helios-300
```

O arquivo sai em `docs/hardware/predator-helios-300.md`. A máquina de referência é o Acer Predator
Helios 300 (PLANEJAMENTO 14.4). A segunda máquina, típica de escritório e sem placa de vídeo dedicada,
entra no G14V com outro `--nome`.

A VRAM que o Windows informa pelo WMI satura em 4 GB. Quando a memória da placa importar para um
ensaio, vale a ficha do fabricante.
