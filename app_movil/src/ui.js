import { useState } from "react";
import { ActivityIndicator, FlatList, Modal, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { color, estados } from "./tema";

export function Tarjeta({ children, style }) {
  return <View style={[s.tarjeta, style]}>{children}</View>;
}

export function Boton({ titulo, onPress, variante = "primario", deshabilitado, cargando }) {
  const v = s["boton_" + variante];
  const t = s["botonTexto_" + variante];
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled: !!(deshabilitado || cargando) }}
      disabled={deshabilitado || cargando}
      onPress={onPress}
      style={({ pressed }) => [s.boton, v, (deshabilitado || cargando) && s.botonDeshabilitado, pressed && s.botonPresionado]}
    >
      {cargando ? <ActivityIndicator color={variante === "primario" ? color.blanco : color.rojo} /> : <Text style={[s.botonTexto, t]}>{titulo}</Text>}
    </Pressable>
  );
}

export function Campo({ etiqueta, error, multilinea, ...props }) {
  return (
    <View style={s.campo}>
      <Text style={s.etiqueta}>{etiqueta}</Text>
      <TextInput
        placeholderTextColor="#9A9A9A"
        style={[s.input, multilinea && s.inputMulti, error && s.inputError]}
        multiline={multilinea}
        textAlignVertical={multilinea ? "top" : "center"}
        {...props}
      />
      {error ? <Text style={s.error}>{error}</Text> : null}
    </View>
  );
}

// Lista desplegable simple (React Native no trae un «select» nativo).
export function Selector({ etiqueta, opciones, valor, onCambio, vacio, error }) {
  const [abierto, setAbierto] = useState(false);
  const actual = opciones.find((o) => String(o.id) === String(valor));
  const lista = vacio ? [{ id: "", nombre: vacio }, ...opciones] : opciones;
  return (
    <View style={s.campo}>
      <Text style={s.etiqueta}>{etiqueta}</Text>
      <Pressable accessibilityRole="button" onPress={() => setAbierto(true)} style={[s.input, s.selector, error && s.inputError]}>
        <Text style={{ color: color.tinta, flex: 1 }}>{actual ? actual.nombre : vacio || "Seleccione…"}</Text>
        <Text style={{ color: color.gris }}>▾</Text>
      </Pressable>
      {error ? <Text style={s.error}>{error}</Text> : null}
      <Modal visible={abierto} transparent animationType="fade" onRequestClose={() => setAbierto(false)}>
        <Pressable style={s.velo} onPress={() => setAbierto(false)}>
          <View style={s.hoja}>
            <Text style={s.hojaTitulo}>{etiqueta.replace(" *", "")}</Text>
            <FlatList
              data={lista}
              keyExtractor={(o) => String(o.id)}
              renderItem={({ item }) => (
                <Pressable
                  style={s.opcion}
                  onPress={() => {
                    onCambio(item.id);
                    setAbierto(false);
                  }}
                >
                  <Text style={[s.opcionTexto, String(item.id) === String(valor ?? "") && { color: color.rojo, fontWeight: "700" }]}>{item.nombre}</Text>
                </Pressable>
              )}
            />
          </View>
        </Pressable>
      </Modal>
    </View>
  );
}

export function Chip({ estado, texto }) {
  const c = estados[estado] || estados.INGRESADO;
  return (
    <View style={[s.chip, { backgroundColor: c.fondo }]}>
      <Text style={[s.chipTexto, { color: c.texto }]}>{texto}</Text>
    </View>
  );
}

export function Cargando({ texto = "Cargando…" }) {
  return (
    <View style={s.cargando}>
      <ActivityIndicator color={color.rojo} />
      <Text style={{ color: color.gris, marginTop: 8 }}>{texto}</Text>
    </View>
  );
}

export const s = StyleSheet.create({
  tarjeta: { backgroundColor: color.blanco, borderRadius: 12, padding: 16, marginBottom: 12, shadowColor: "#000", shadowOpacity: 0.06, shadowRadius: 6, shadowOffset: { width: 0, height: 2 }, elevation: 1 },
  boton: { minHeight: 48, borderRadius: 8, alignItems: "center", justifyContent: "center", paddingHorizontal: 16, borderWidth: 1.5, marginTop: 8 },
  boton_primario: { backgroundColor: color.rojo, borderColor: color.rojo },
  boton_secundario: { backgroundColor: color.blanco, borderColor: color.rojo },
  boton_neutro: { backgroundColor: color.blanco, borderColor: "#BDBDBD" },
  botonTexto: { fontSize: 16, fontWeight: "600" },
  botonTexto_primario: { color: color.blanco },
  botonTexto_secundario: { color: color.rojo },
  botonTexto_neutro: { color: color.tinta },
  botonDeshabilitado: { opacity: 0.55 },
  botonPresionado: { opacity: 0.8 },
  campo: { marginBottom: 12 },
  etiqueta: { fontWeight: "600", color: color.tinta, marginBottom: 6 },
  input: { borderWidth: 1, borderColor: "#BDBDBD", borderRadius: 8, paddingHorizontal: 12, minHeight: 48, fontSize: 16, color: color.tinta, backgroundColor: color.blanco },
  inputMulti: { minHeight: 96, paddingTop: 10 },
  inputError: { borderColor: color.rojo },
  selector: { flexDirection: "row", alignItems: "center" },
  error: { color: color.rojo, marginTop: 4 },
  velo: { flex: 1, backgroundColor: "rgba(0,0,0,.35)", justifyContent: "flex-end" },
  hoja: { backgroundColor: color.blanco, borderTopLeftRadius: 16, borderTopRightRadius: 16, maxHeight: "70%", paddingBottom: 24 },
  hojaTitulo: { fontWeight: "700", fontSize: 16, padding: 16, borderBottomWidth: 1, borderBottomColor: color.gris200 },
  opcion: { paddingHorizontal: 16, paddingVertical: 14, borderBottomWidth: 1, borderBottomColor: color.gris200 },
  opcionTexto: { fontSize: 16, color: color.tinta },
  chip: { borderRadius: 999, paddingHorizontal: 10, paddingVertical: 3, alignSelf: "flex-start" },
  chipTexto: { fontSize: 12, fontWeight: "600" },
  cargando: { alignItems: "center", padding: 32 },
  ayuda: { color: color.gris, fontSize: 14, lineHeight: 20 },
  h2: { fontSize: 17, fontWeight: "700", color: color.tinta, marginBottom: 8 },
  codigo: { color: color.rojo, fontWeight: "700", fontSize: 13 },
  titulo: { fontSize: 17, fontWeight: "700", color: color.tinta, marginTop: 4 },
  meta: { color: color.gris, fontSize: 13, marginTop: 2 },
});
