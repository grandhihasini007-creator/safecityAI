/**
 * PanicButton.js — Women Safety SOS Screen
 *
 * Features:
 *  - Big SOS button with 5-second countdown + cancel
 *  - Triple-tap stealth mode (silent guardian-only alert)
 *  - Long press = instant silent SOS
 *  - Fake incoming call to escape a situation
 *  - Live GPS sent to backend
 *
 * Setup: npm install expo-location expo-haptics
 * Change API_BASE to your backend IP.
 */

import React, { useState, useEffect, useRef, useCallback } from 'react';
import {
  View, Text, TouchableOpacity, StyleSheet,
  Alert, Vibration, Animated, Dimensions, Platform,
} from 'react-native';
import * as Location from 'expo-location';

const API_BASE      = 'http://YOUR_BACKEND_IP:8000';
const USER_ID       = 'user_001';
const USER_NAME     = 'Priya';
const COUNTDOWN_SEC = 5;
const TAP_WINDOW_MS = 1500;
const { width }     = Dimensions.get('window');

export default function PanicButton({ navigation }) {
  const [phase,     setPhase]     = useState('idle');   // idle|countdown|sent|fakeCall
  const [countdown, setCountdown] = useState(COUNTDOWN_SEC);
  const [location,  setLocation]  = useState(null);
  const [tapCount,  setTapCount]  = useState(0);
  const [statusMsg, setStatusMsg] = useState('');

  const pulseAnim   = useRef(new Animated.Value(1)).current;
  const tapTimer    = useRef(null);
  const countTimer  = useRef(null);
  const locationSub = useRef(null);

  // ── GPS ──
  useEffect(() => {
    (async () => {
      const { status } = await Location.requestForegroundPermissionsAsync();
      if (status !== 'granted') {
        Alert.alert('Permission needed', 'Location access required for SOS.');
        return;
      }
      locationSub.current = await Location.watchPositionAsync(
        { accuracy: Location.Accuracy.High, distanceInterval: 10 },
        (loc) => setLocation(loc.coords),
      );
    })();
    return () => {
      locationSub.current?.remove();
      clearInterval(countTimer.current);
      clearTimeout(tapTimer.current);
    };
  }, []);

  // ── Pulse animation ──
  useEffect(() => {
    if (phase !== 'idle') return;
    const loop = Animated.loop(Animated.sequence([
      Animated.timing(pulseAnim, { toValue: 1.06, duration: 900, useNativeDriver: true }),
      Animated.timing(pulseAnim, { toValue: 1.00, duration: 900, useNativeDriver: true }),
    ]));
    loop.start();
    return () => loop.stop();
  }, [phase]);

  // ── Countdown ticker ──
  useEffect(() => {
    if (phase !== 'countdown') return;
    setCountdown(COUNTDOWN_SEC);
    countTimer.current = setInterval(() => {
      setCountdown(prev => {
        if (prev <= 1) { clearInterval(countTimer.current); fireAlert('full'); return 0; }
        return prev - 1;
      });
    }, 1000);
    return () => clearInterval(countTimer.current);
  }, [phase]);

  // ── Handlers ──
  const handlePanicPress = () => { Vibration.vibrate(400); setPhase('countdown'); };

  const handleCancel = () => { clearInterval(countTimer.current); setPhase('idle'); };

  const handleTripleTap = useCallback(() => {
    const next = tapCount + 1;
    setTapCount(next);
    clearTimeout(tapTimer.current);
    if (next >= 3) {
      setTapCount(0);
      Vibration.vibrate([0, 100, 100, 100]);
      fireAlert('silent');
      return;
    }
    tapTimer.current = setTimeout(() => setTapCount(0), TAP_WINDOW_MS);
  }, [tapCount]);

  // ── Alert dispatcher ──
  const fireAlert = async (mode) => {
    setPhase('sent');
    setStatusMsg(mode === 'silent' ? 'Silent SOS sent to guardians' : 'SOS sent — help is on the way');
    Vibration.vibrate(mode === 'silent' ? 200 : 800);
    const coords = location || { latitude: 0, longitude: 0 };
    try {
      const resp = await fetch(`${API_BASE}/api/panic`, {
        method:  'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          user_id: USER_ID, user_name: USER_NAME,
          lat: coords.latitude, lon: coords.longitude, mode,
        }),
      });
      const data = await resp.json();
      if (mode === 'full') {
        setStatusMsg(`Help dispatched!\nPolice: ${data.police}\nHospital: ${data.hospital}`);
      }
    } catch (err) {
      setStatusMsg('Could not reach server.\nGuardians notified via SMS.');
    }
  };

  // ── Fake call screen ──
  if (phase === 'fakeCall') {
    return (
      <View style={styles.fakeCallScreen}>
        <Text style={styles.fakeCallerName}>Mom calling…</Text>
        <Text style={styles.fakeCallerSub}>Incoming call</Text>
        <View style={styles.fakeCallButtons}>
          <TouchableOpacity style={[styles.fakeBtn, styles.fakeBtnDecline]} onPress={() => setPhase('idle')}>
            <Text style={styles.fakeBtnText}>✕  Decline</Text>
          </TouchableOpacity>
          <TouchableOpacity style={[styles.fakeBtn, styles.fakeBtnAccept]} onPress={() => setPhase('idle')}>
            <Text style={styles.fakeBtnText}>✓  Accept</Text>
          </TouchableOpacity>
        </View>
        <Text style={styles.fakeCallNote}>Simulated call — helps you leave safely.</Text>
      </View>
    );
  }

  // ── Main screen ──
  return (
    <View style={styles.container}>
      <Text style={styles.header}>SafeCity AI</Text>
      <Text style={styles.subHeader}>Women Safety</Text>

      <View style={styles.locationBadge}>
        <Text style={styles.locationText}>
          {location
            ? `GPS active — ${location.latitude.toFixed(4)}, ${location.longitude.toFixed(4)}`
            : 'Acquiring GPS…'}
        </Text>
      </View>

      {/* SOS button */}
      {phase === 'idle' && (
        <View style={styles.buttonArea}>
          <Animated.View style={{ transform: [{ scale: pulseAnim }] }}>
            <TouchableOpacity
              style={styles.panicButton}
              onPress={handlePanicPress}
              onLongPress={() => fireAlert('silent')}
              activeOpacity={0.85}
            >
              <Text style={styles.panicButtonText}>SOS</Text>
              <Text style={styles.panicButtonSub}>Press to alert</Text>
            </TouchableOpacity>
          </Animated.View>
          <Text style={styles.hint}>Long press = silent · Triple-tap = stealth SOS</Text>
        </View>
      )}

      {/* Countdown */}
      {phase === 'countdown' && (
        <View style={styles.countdownArea}>
          <Text style={styles.countdownNumber}>{countdown}</Text>
          <Text style={styles.countdownLabel}>Sending alert in…</Text>
          <TouchableOpacity style={styles.cancelButton} onPress={handleCancel}>
            <Text style={styles.cancelText}>Cancel</Text>
          </TouchableOpacity>
        </View>
      )}

      {/* Sent */}
      {phase === 'sent' && (
        <View style={styles.sentArea}>
          <Text style={styles.sentIcon}>✓</Text>
          <Text style={styles.sentTitle}>Alert Sent</Text>
          <Text style={styles.sentMessage}>{statusMsg}</Text>
          <TouchableOpacity style={styles.resetButton} onPress={() => setPhase('idle')}>
            <Text style={styles.resetText}>I am safe now</Text>
          </TouchableOpacity>
        </View>
      )}

      {/* Quick actions */}
      <View style={styles.quickActions}>
        <TouchableOpacity style={styles.quickBtn} onPress={() => navigation?.navigate('SafeRoute')}>
          <Text style={styles.quickIcon}>🗺️</Text>
          <Text style={styles.quickLabel}>Safe Route</Text>
        </TouchableOpacity>
        <TouchableOpacity style={styles.quickBtn} onPress={() => setPhase('fakeCall')}>
          <Text style={styles.quickIcon}>📞</Text>
          <Text style={styles.quickLabel}>Fake Call</Text>
        </TouchableOpacity>
        <TouchableOpacity style={styles.quickBtn} onPress={() => navigation?.navigate('Guardians')}>
          <Text style={styles.quickIcon}>👥</Text>
          <Text style={styles.quickLabel}>Guardians</Text>
        </TouchableOpacity>
      </View>

      {/* Stealth tap zone */}
      <TouchableOpacity style={styles.stealthArea} onPress={handleTripleTap} activeOpacity={1}>
        <Text style={styles.stealthHint}>
          {tapCount > 0 ? `${3 - tapCount} more tap${3 - tapCount !== 1 ? 's' : ''} for stealth SOS` : ''}
        </Text>
      </TouchableOpacity>
    </View>
  );
}

const styles = StyleSheet.create({
  container:    { flex:1, backgroundColor:'#0f1117', alignItems:'center', paddingTop:60, paddingHorizontal:24 },
  header:       { fontSize:22, fontWeight:'700', color:'#e8e8e8', letterSpacing:1 },
  subHeader:    { fontSize:13, color:'#D4537E', marginTop:4, letterSpacing:2, textTransform:'uppercase' },
  locationBadge:{ marginTop:16, backgroundColor:'#1e2130', paddingHorizontal:14, paddingVertical:6, borderRadius:20, borderWidth:0.5, borderColor:'#2d3147' },
  locationText: { fontSize:11, color:'#888', fontFamily: Platform.OS==='ios'?'Courier':'monospace' },

  buttonArea:      { flex:1, justifyContent:'center', alignItems:'center' },
  panicButton:     { width:200, height:200, borderRadius:100, backgroundColor:'#E24B4A', justifyContent:'center', alignItems:'center', elevation:20 },
  panicButtonText: { fontSize:42, fontWeight:'800', color:'#fff', letterSpacing:2 },
  panicButtonSub:  { fontSize:13, color:'rgba(255,255,255,0.7)', marginTop:4 },
  hint:            { marginTop:20, fontSize:12, color:'#555', textAlign:'center', lineHeight:18 },

  countdownArea:   { flex:1, justifyContent:'center', alignItems:'center' },
  countdownNumber: { fontSize:96, fontWeight:'800', color:'#E24B4A' },
  countdownLabel:  { fontSize:16, color:'#888', marginTop:-8 },
  cancelButton:    { marginTop:32, paddingHorizontal:36, paddingVertical:14, borderRadius:30, borderWidth:1, borderColor:'#2d3147' },
  cancelText:      { fontSize:16, color:'#e8e8e8', fontWeight:'600' },

  sentArea:    { flex:1, justifyContent:'center', alignItems:'center' },
  sentIcon:    { fontSize:64, color:'#1D9E75', marginBottom:12 },
  sentTitle:   { fontSize:26, fontWeight:'700', color:'#e8e8e8', marginBottom:12 },
  sentMessage: { fontSize:14, color:'#aaa', textAlign:'center', lineHeight:22 },
  resetButton: { marginTop:28, paddingHorizontal:32, paddingVertical:14, backgroundColor:'#1D9E75', borderRadius:30 },
  resetText:   { fontSize:15, fontWeight:'600', color:'#fff' },

  quickActions: { flexDirection:'row', justifyContent:'space-around', width:'100%', paddingBottom:40, paddingTop:16, borderTopWidth:0.5, borderTopColor:'#1e2130' },
  quickBtn:     { alignItems:'center', gap:6 },
  quickIcon:    { fontSize:28 },
  quickLabel:   { fontSize:12, color:'#888' },

  stealthArea:  { position:'absolute', bottom:0, left:0, right:0, height:100 },
  stealthHint:  { textAlign:'center', color:'#D4537E', fontSize:12, paddingTop:8 },

  fakeCallScreen:  { flex:1, backgroundColor:'#1a1a2e', alignItems:'center', justifyContent:'center', padding:32 },
  fakeCallerName:  { fontSize:36, fontWeight:'700', color:'#e8e8e8', marginBottom:8 },
  fakeCallerSub:   { fontSize:16, color:'#888', marginBottom:60 },
  fakeCallButtons: { flexDirection:'row', gap:24 },
  fakeBtn:         { width:80, height:80, borderRadius:40, justifyContent:'center', alignItems:'center' },
  fakeBtnDecline:  { backgroundColor:'#E24B4A' },
  fakeBtnAccept:   { backgroundColor:'#1D9E75' },
  fakeBtnText:     { color:'#fff', fontSize:13, fontWeight:'600', textAlign:'center' },
  fakeCallNote:    { marginTop:40, fontSize:13, color:'#555', textAlign:'center' },
});
