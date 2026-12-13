import { useMemo, useState } from "react";
import { Alert, KeyboardAvoidingView, Platform, ScrollView, Text } from "react-native";
import { api } from "../api";
import { Boton, Campo, Selector, Tarjeta, s } from "../ui";

export default function Nuevo({ formulario, alCrear }) {
  const f = formulario;
  const [titulo, setTitulo] = useState("");
  const [solicitante, setSolicitante] = useState("");
  const [descripcion, setDescripcion] = useState("");
  const [delegacion, setDelegacion] = useState(f.delegaciones.length === 1 ? f.delegaciones[0].id : "");
  const [responsable, setResponsable] = useState(f.usuario_id);
  const [area, setArea] = useState("");
  const [errores, setErrores] = useState({});
  const [guardando, setGuardando] = useState(false);

  const responsables = useMemo(() => {
    const d = f.delegaciones.find((x) => String(x.id) === String(delegacion));
    return d ? d.responsables : [];
  }, [delegacion, f]);

  function cambiarDelegacion(id) {
    setDelegacion(id);
    const d = f.delegaciones.find((x) => String(x.id) === String(id));
    const lista = d ? d.responsables : [];
    setResponsable(lista.some((r) => r.id === f.usuario_id) ? f.usuario_id : lista[0] ? lista[0].id : "");
    limpiar("delegacion");
  }

  function limpiar(campo) {
    if (errores[campo]) setErrores({ ...errores, [campo]: "" });
  }

  async function guardar() {
    const faltan = {};
    if (!titulo.trim()) faltan.titulo = "Indique el compromiso.";
    if (!solicitante.trim()) faltan.solicitante = "Indique el solicitante.";
    if (!delegacion) faltan.delegacion = "Seleccione la delegación.";
    if (!responsable) faltan.responsable = "Seleccione el responsable.";
    setErrores(faltan);
    if (Object.keys(faltan).length) return;
    setGuardando(true);
    try {
      const c = await api("compromisos/", {
        method: "POST",
        json: { titulo: titulo.trim(), solicitante: solicitante.trim(), descripcion: descripcion.trim(), delegacion, responsable, area_apoyo: area || null },
      });
      Alert.alert("Compromiso ingresado", `${c.codigo} quedó en el tubo de trabajo.`);
      alCrear(c.id);
    } catch (e) {
      if (e.estado === 401) return;
      if (e.campos && Object.keys(e.campos).length) setErrores(e.campos);
      Alert.alert("No se pudo ingresar", e.error || "Revise los datos.");
    } finally {
      setGuardando(false);
    }
  }

  return (
    <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === "ios" ? "padding" : undefined}>
      <ScrollView contentContainerStyle={{ padding: 16 }} keyboardShouldPersistTaps="handled">
        <Tarjeta>
          <Text style={[s.ayuda, { marginBottom: 12 }]}>Los campos con * son obligatorios. El código TUB se asigna automáticamente.</Text>
          <Campo etiqueta="Compromiso *" value={titulo} onChangeText={(t) => { setTitulo(t); limpiar("titulo"); }} maxLength={150} placeholder="Ej.: Retiro de microbasural" error={errores.titulo} />
          <Campo etiqueta="Solicitante *" value={solicitante} onChangeText={(t) => { setSolicitante(t); limpiar("solicitante"); }} maxLength={120} placeholder="Vecino, JJVV u organización" error={errores.solicitante} />
          <Campo etiqueta="Detalle" value={descripcion} onChangeText={setDescripcion} maxLength={1500} multilinea />
          {f.delegaciones.length > 1 ? (
            <Selector etiqueta="Delegación *" opciones={f.delegaciones.map((d) => ({ id: d.id, nombre: `${d.codigo} · ${d.nombre}` }))} valor={delegacion} onCambio={cambiarDelegacion} error={errores.delegacion} />
          ) : null}
          <Selector etiqueta="Responsable *" opciones={responsables} valor={responsable} onCambio={(v) => { setResponsable(v); limpiar("responsable"); }} error={errores.responsable} />
          <Selector etiqueta="Área de apoyo" opciones={f.areas_apoyo} valor={area} onCambio={setArea} vacio="Sin área de apoyo" error={errores.area_apoyo} />
          <Boton titulo="Ingresar al tubo" onPress={guardar} cargando={guardando} />
        </Tarjeta>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}
