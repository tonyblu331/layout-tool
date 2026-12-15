# Layout Tool en español

Organiza piezas de un modelo 3D, prepara una vista explosionada y comprueba cómo se mueve cada grupo. El núcleo funciona con Python sin abrir Blender ni Maya.

[Ver el vídeo de 14 segundos](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/video/reel.mp4) · [Escenas editables](../demos/) · [Configuración de MCP](code-mode.md)

Desde la carpeta del proyecto, con Python 3.11 o posterior y un entorno virtual activo, ejecuta lo siguiente.

```sh
python -m pip install ".[code]"
python examples/level.py
python examples/code_demo.py
python examples/mcp_demo.py examples/motor.json
```

**La lámpara vuelve a su posición inicial, pero la pantalla se inclina al subir.** Mide la diferencia de altura entre dos extremos del difusor. Al compensar solo 30° de los 35° de elevación, el error supera la tolerancia en 45 de 49 fotogramas. Al compensar los 35°, ambos extremos se mantienen a la misma altura. [Ver el ejemplo](../examples/level.py).

**Para el agente**, conserva los identificadores originales de las piezas. Envía la geometría simplificada y los controles una vez. En la misma sesión, usa `rig_id` y los nuevos fotogramas clave. En el motor de 17 piezas, la petición pasó de 2.424 a 1.207 tokens de entrada con el mismo resultado. El registro inicial tiene un coste aparte. [Ver la medición](mcp.md#reproduce-the-context-measurement).

La vista explosionada sirve para explicar el montaje. Hace falta comprobar por separado si las piezas se cruzan durante el recorrido.
