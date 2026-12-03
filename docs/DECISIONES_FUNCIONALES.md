# Decisiones funcionales confirmadas

1. Aplicación de escritorio Windows x64, en español, desarrollada con Python 3.12 + PyQt5.
2. Persistencia local con SQLite; no requiere conexión a Internet durante el uso.
3. El destino predeterminado es la carpeta de entrada.
4. El usuario puede elegir otra carpeta destino. El usuario se encarga manualmente de trasladar después esa biblioteca al disco físico que corresponda.
5. Los elementos dudosos o no identificados se agruparán en `_PENDIENTE_REVISION` cuando se implemente el organizador.
6. Primera versión: solo archivos de vídeo. Subtítulos y otros auxiliares se ignoran y no se mueven.
7. No se calcula hash ni se inspecciona el contenido para buscar duplicados. Los posibles duplicados se presentan para decisión manual.
8. Nunca sobrescribir archivos existentes.
9. No inferir temporadas o números de episodio cuando la evidencia sea insuficiente.
10. No renumerar huecos. Conservar los números originales e informar ausencias internas.
11. No asumir episodios finales faltantes sin un total esperado conocido.
12. Conservar calificadores que distingan versiones o procedencias, como `(Corea)` o `(turca)`.
13. No desarrollar la identidad visual definitiva antes de la fase prevista; se realizará con Figma/Canva.
14. No instalar .NET ni requerir SDK de .NET para desarrollar o ejecutar esta versión.
