import { useState } from "react";
import { Image, KeyboardAvoidingView, Platform, ScrollView, Text, View } from "react-native";
import { ingresar } from "../api";
import { color } from "../tema";
import { Boton, Campo, Tarjeta, s } from "../ui";

export default function Ingreso({ servidorInicial, mensaje, alIngresar }) {
  const [servidor, setServidor] = useState(servidorInicial || "");
  const [ident, setIdent] = useState("");
  const [clave, setClave] = useState("");
  const [error, setError] = useState(mensaje || "");
  const [cargando, setCargando] = useState(false);

  async function enviar() {
    if (!servidor.trim() || !ident.trim() || !clave) {
      setError("Complete servidor, usuario y contraseña.");
      return;
    }
    setError("");
    setCargando(true);
    try {
      const d = await ingresar(servidor, ident.trim(), clave);
      alIngresar(d.usuario);
    } catch (e) {
      setError(e.error || "No se pudo ingresar.");
    } finally {
      setCargando(false);
    }
  }

  return (
    <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === "ios" ? "padding" : undefined}>
      <ScrollView contentContainerStyle={{ padding: 16 }} keyboardShouldPersistTaps="handled">
        <View style={{ backgroundColor: color.rojo, borderRadius: 12, padding: 20, alignItems: "center", marginBottom: 16 }}>
          <Image source={require("../../assets/logo-blanco.png")} style={{ width: 222, height: 61 }} resizeMode="contain" accessibilityLabel="Ilustre Municipalidad de La Serena" />
          <Text style={{ color: color.blanco, fontSize: 18, fontWeight: "700", marginTop: 12 }}>Tubo de trabajo</Text>
          <Text style={{ color: color.blanco, opacity: 0.9, marginTop: 2 }}>Sistema de Gestión de Requerimientos</Text>
        </View>
        <Tarjeta>
          {error ? (
            <View style={{ backgroundColor: color.rosa, borderRadius: 8, padding: 12, marginBottom: 12 }} accessibilityLiveRegion="polite">
              <Text style={{ color: color.rojoOscuro }}>{error}</Text>
            </View>
          ) : null}
          <Campo etiqueta="Servidor" value={servidor} onChangeText={setServidor} placeholder="Ej.: 18.230.10.20 o http://servidor:8000" autoCapitalize="none" autoCorrect={false} keyboardType="url" />
          <Campo etiqueta="Usuario o correo" value={ident} onChangeText={setIdent} autoCapitalize="none" autoCorrect={false} autoComplete="username" />
          <Campo etiqueta="Contraseña" value={clave} onChangeText={setClave} secureTextEntry autoComplete="password" onSubmitEditing={enviar} returnKeyType="go" />
          <Boton titulo="Ingresar" onPress={enviar} cargando={cargando} />
          <Text style={[s.ayuda, { marginTop: 12 }]}>Use la misma cuenta del sitio web. Si tiene una clave provisoria, cámbiela primero en el sitio.</Text>
        </Tarjeta>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}
