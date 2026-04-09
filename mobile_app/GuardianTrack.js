/**
 * GuardianTrack.js — Guardian management + live location sharing
 *
 * Setup: npm install @react-native-async-storage/async-storage expo-location
 */

import React, { useState, useEffect, useRef } from 'react';
import {
  View, Text, TextInput, TouchableOpacity,
  ScrollView, StyleSheet, Alert, Switch,
} from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import * as Location from 'expo-location';

const API_BASE    = 'http://YOUR_BACKEND_IP:8000';
const USER_ID     = 'user_001';
const STORAGE_KEY = 'safecity_guardians';

export default function GuardianTrack() {
  const [guardians, setGuardians] = useState([]);
  const [tracking,  setTracking]  = useState(false);
  const [location,  setLocation]  = useState(null);
  const [newName,   setNewName]   = useState('');
  const [newPhone,  setNewPhone]  = useState('');
  const [newEmail,  setNewEmail]  = useState('');
  const locationRef = useRef(null);

  useEffect(() => {
    (async () => {
      const stored = await AsyncStorage.getItem(STORAGE_KEY);
      if (stored) setGuardians(JSON.parse(stored));
    })();
    return () => locationRef.current?.remove();
  }, []);

  const saveGuardians = async (list) => {
    setGuardians(list);
    await AsyncStorage.setItem(STORAGE_KEY, JSON.stringify(list));
  };

  const addGuardian = () => {
    if (!newName.trim() || !newPhone.trim()) {
      Alert.alert('Missing info', 'Name and phone are required.');
      return;
    }
    saveGuardians([...guardians, {
      id: Date.now().toString(),
      name: newName.trim(), phone: newPhone.trim(), email: newEmail.trim(),
    }]);
    setNewName(''); setNewPhone(''); setNewEmail('');
  };

  const removeGuardian = (id) => {
    Alert.alert('Remove guardian', 'Are you sure?', [
      { text: 'Cancel', style: 'cancel' },
      { text: 'Remove', style: 'destructive',
        onPress: () => saveGuardians(guardians.filter(g => g.id !== id)) },
    ]);
  };

  const toggleTracking = async (val) => {
    if (val) {
      const { status } = await Location.requestForegroundPermissionsAsync();
      if (status !== 'granted') { Alert.alert('Permission needed'); return; }
      setTracking(true);
      locationRef.current = await Location.watchPositionAsync(
        { accuracy: Location.Accuracy.High, timeInterval: 15000, distanceInterval: 20 },
        async (loc) => {
          setLocation(loc.coords);
          try {
            await fetch(`${API_BASE}/api/panic`, {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({
                user_id: USER_ID, lat: loc.coords.latitude,
                lon: loc.coords.longitude, mode: 'location_update',
              }),
            });
          } catch (_) {}
        }
      );
    } else {
      locationRef.current?.remove();
      setTracking(false);
    }
  };

  return (
    <ScrollView style={styles.container} contentContainerStyle={{ paddingBottom: 60 }}>
      <Text style={styles.header}>Guardian Contacts</Text>
      <Text style={styles.subHeader}>Alerted when you trigger SOS.</Text>

      {/* Live tracking */}
      <View style={styles.trackingCard}>
        <View style={{ flex: 1 }}>
          <Text style={styles.trackingTitle}>Share live location</Text>
          <Text style={styles.trackingDesc}>
            {tracking
              ? `Sharing with ${guardians.length} guardian${guardians.length !== 1 ? 's' : ''}`
              : 'Guardians can see you in real time'}
          </Text>
          {tracking && location && (
            <Text style={styles.locationText}>
              {location.latitude.toFixed(5)}, {location.longitude.toFixed(5)}
            </Text>
          )}
        </View>
        <Switch value={tracking} onValueChange={toggleTracking}
          trackColor={{ false:'#2d3147', true:'#1D9E75' }} thumbColor="#fff" />
      </View>

      {/* Guardian list */}
      <Text style={styles.sectionLabel}>Your guardians ({guardians.length})</Text>
      {guardians.length === 0 && (
        <Text style={styles.emptyText}>No guardians yet. Add at least one below.</Text>
      )}
      {guardians.map((g) => (
        <View key={g.id} style={styles.guardianCard}>
          <View style={styles.avatar}>
            <Text style={styles.avatarText}>{g.name.charAt(0).toUpperCase()}</Text>
          </View>
          <View style={{ flex: 1 }}>
            <Text style={styles.guardianName}>{g.name}</Text>
            <Text style={styles.guardianDetail}>{g.phone}</Text>
            {g.email ? <Text style={styles.guardianDetail}>{g.email}</Text> : null}
          </View>
          <TouchableOpacity onPress={() => removeGuardian(g.id)} style={styles.removeBtn}>
            <Text style={styles.removeBtnText}>✕</Text>
          </TouchableOpacity>
        </View>
      ))}

      {/* Add form */}
      <Text style={styles.sectionLabel}>Add a guardian</Text>
      <View style={styles.form}>
        <TextInput style={styles.input} value={newName} onChangeText={setNewName}
          placeholder="Full name" placeholderTextColor="#555" />
        <TextInput style={styles.input} value={newPhone} onChangeText={setNewPhone}
          placeholder="Phone number" placeholderTextColor="#555" keyboardType="phone-pad" />
        <TextInput style={styles.input} value={newEmail} onChangeText={setNewEmail}
          placeholder="Email (optional)" placeholderTextColor="#555"
          keyboardType="email-address" autoCapitalize="none" />
        <TouchableOpacity style={styles.addButton} onPress={addGuardian}>
          <Text style={styles.addButtonText}>Add guardian</Text>
        </TouchableOpacity>
      </View>

      <View style={styles.tipBox}>
        <Text style={styles.tipText}>
          Tip: Add at least 2 guardians — a family member and a trusted friend.
          They receive your GPS location and a direct map link.
        </Text>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container:     { flex:1, backgroundColor:'#0f1117', padding:20 },
  header:        { fontSize:22, fontWeight:'700', color:'#e8e8e8', marginBottom:4 },
  subHeader:     { fontSize:13, color:'#888', marginBottom:20 },
  sectionLabel:  { fontSize:12, color:'#555', textTransform:'uppercase', letterSpacing:1, marginBottom:10, marginTop:20 },

  trackingCard:  { backgroundColor:'#1e2130', borderRadius:12, padding:16, flexDirection:'row', alignItems:'center', borderWidth:0.5, borderColor:'#2d3147' },
  trackingTitle: { fontSize:15, fontWeight:'600', color:'#e8e8e8', marginBottom:2 },
  trackingDesc:  { fontSize:12, color:'#888' },
  locationText:  { fontSize:11, color:'#1D9E75', marginTop:4, fontFamily:'monospace' },

  emptyText:     { fontSize:13, color:'#555', fontStyle:'italic', marginBottom:8 },

  guardianCard:  { backgroundColor:'#1e2130', borderRadius:10, padding:12, flexDirection:'row', alignItems:'center', marginBottom:8, borderWidth:0.5, borderColor:'#2d3147' },
  avatar:        { width:40, height:40, borderRadius:20, backgroundColor:'#D4537E33', justifyContent:'center', alignItems:'center', marginRight:12 },
  avatarText:    { fontSize:16, fontWeight:'700', color:'#D4537E' },
  guardianName:  { fontSize:14, fontWeight:'600', color:'#e8e8e8', marginBottom:2 },
  guardianDetail:{ fontSize:12, color:'#888' },
  removeBtn:     { padding:8 },
  removeBtnText: { fontSize:16, color:'#555' },

  form:          { backgroundColor:'#1e2130', borderRadius:12, padding:16 },
  input:         { backgroundColor:'#0f1117', borderRadius:8, padding:12, color:'#e8e8e8', fontSize:14, borderWidth:0.5, borderColor:'#2d3147', marginBottom:10 },
  addButton:     { backgroundColor:'#D4537E', borderRadius:10, padding:13, alignItems:'center' },
  addButtonText: { fontSize:15, fontWeight:'600', color:'#fff' },

  tipBox:        { backgroundColor:'#378ADD11', borderRadius:10, padding:12, marginTop:20, borderWidth:0.5, borderColor:'#378ADD33' },
  tipText:       { fontSize:12, color:'#378ADD', lineHeight:18 },
});
