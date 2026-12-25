# Android Kiosk Wrapper (Fase 3)

En Android Studio crea una app vacía en Kotlin/Java con:
- `WebView` a pantalla completa (orientación horizontal fija `landscape`).
- `FLAG_KEEP_SCREEN_ON` activado.
- Carga de `file:///android_asset/web/index.html` (copiando la carpeta `client/web`).
- Interfaz JavaScript `AndroidBridge` con el método `openGoogleHome()` que lance el `Intent` del paquete `com.google.android.apps.chromecast.app`.
