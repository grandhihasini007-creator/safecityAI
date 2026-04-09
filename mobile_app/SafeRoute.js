/**
 * SafeRoute.js — All-in-one safe route finder
 * Shows: crime score + AQI pollution + traffic + accident history
 * Recommends the best route combining all 4 factors.
 */

import React, { useState } from 'react';
import {
  View, Text, TextInput, TouchableOpacity,
  ScrollView, StyleSheet, ActivityIndicator, Alert, Switch,
} from 'react-native';

const API_BASE    = 'http://YOUR_BACKEND_IP:8000';
const RISK_COLORS = { LOW:'#639922', MEDIUM:'#EF9F27', HIGH:'#E24B4A' };
const TRAFFIC_COLORS = ['','#639922','#9FE1CB','#EF9F27','#D85A30','#E24B4A'];

export default function SafeRoute() {
  const [startLat, setStartLat] = useState('17.3850');
  const [startLon, setStartLon] = useState('78.4867');
  const [endLat,   setEndLat]   = useState('17.4400');
  const [endLon,   setEndLon]   = useState('78.3489');
  const [healthSensitive, setHealthSensitive] = useState(false);
  const [routes,   setRoutes]   = useState(null);
  const [traffic,  setTraffic]  = useState(null);
  const [pollution,setPollution]= useState(null);
  const [loading,  setLoading]  = useState(false);

  const fetchAll = async () => {
    setLoading(true); setRoutes(null);
    try {
      // Fetch safe routes + current traffic + pollution concurrently
      const [routeResp, trafficResp, pollutionResp] = await Promise.all([
        fetch(`${API_BASE}/api/safe-route`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            start_lat: parseFloat(startLat), start_lon: parseFloat(startLon),
            end_lat:   parseFloat(endLat),   end_lon:   parseFloat(endLon),
            hour:      new Date().getHours(), health_sensitive: healthSensitive,
          }),
        }),
        fetch(`${API_BASE}/api/traffic?lat=${endLat}&lon=${endLon}`),
        fetch(`${API_BASE}/api/pollution?lat=${endLat}&lon=${endLon}`),
      ]);

      const [routeData, trafficData, pollutionData] = await Promise.all([
        routeResp.json(), trafficResp.json(), pollutionResp.json(),
      ]);

      setRoutes(routeData);
      setTraffic(trafficData);
      setPollution(pollutionData);
    } catch (err) {
      Alert.alert('Error', 'Could not reach server. Check your connection.');
    } finally {
      setLoading(false);
    }
  };

  const RouteCard = ({ route, isRecommended }) => {
    const rc = RISK_COLORS[route.risk_level] || '#888';
    const tc = TRAFFIC_COLORS[route.traffic_level || 1] || '#639922';
    return (
      <View style={[styles.routeCard, isRecommended && styles.routeCardBest]}>
        {isRecommended && (
          <View style={styles.bestBadge}>
            <Text style={styles.bestBadgeText}>Safest route</Text>
          </View>
        )}

        <View style={styles.routeHeader}>
          <Text style={styles.routeName}>{route.name}</Text>
          <View style={[styles.riskBadge, { backgroundColor: rc+'22', borderColor: rc }]}>
            <Text style={[styles.riskText, { color: rc }]}>{route.risk_level}</Text>
          </View>
        </View>

        {/* Stats grid - all 4 factors */}
        <View style={styles.statsGrid}>
          <Stat label="Distance"   value={`${route.distance_km} km`} />
          <Stat label="Duration"   value={`${route.duration_min} min`} />
          <Stat label="AQI"        value={`${route.aqi} — ${route.aqi_label}`}
                color={route.aqi_color} />
          <Stat label="Traffic"    value={route.traffic_label || 'Light'}
                color={tc} />
          <Stat label="Crime risk" value={`${route.crime_score}/10`}
                color={route.crime_score > 6 ? '#E24B4A' : route.crime_score > 3 ? '#EF9F27' : '#639922'} />
          <Stat label="Delay"      value={`+${route.delay_minutes || 0} min`} />
        </View>

        {/* Score breakdown bar */}
        <View style={styles.breakdownRow}>
          {route.breakdown && Object.entries(route.breakdown).map(([key, val]) => (
            <View key={key} style={styles.breakdownItem}>
              <Text style={styles.breakdownLabel}>{key}</Text>
              <View style={[styles.breakdownBar,
                { width: `${Math.min(val/8*100, 100)}%`,
                  backgroundColor: val > 4 ? '#E24B4A' : val > 2 ? '#EF9F27' : '#639922' }]}/>
            </View>
          ))}
        </View>

        {isRecommended && routes?.reason && (
          <View style={styles.reasonBox}>
            <Text style={styles.reasonText}>{routes.reason}</Text>
          </View>
        )}
        {routes?.warning && isRecommended && (
          <View style={styles.warningBox}>
            <Text style={styles.warningText}>⚠ {routes.warning}</Text>
          </View>
        )}
      </View>
    );
  };

  const Stat = ({ label, value, color }) => (
    <View style={styles.statItem}>
      <Text style={styles.statLabel}>{label}</Text>
      <Text style={[styles.statValue, color && { color }]}>{value}</Text>
    </View>
  );

  return (
    <ScrollView style={styles.container} contentContainerStyle={{ paddingBottom: 40 }}>
      <Text style={styles.header}>Safe Route Finder</Text>
      <Text style={styles.subHeader}>Crime · Air quality · Traffic · Accident history</Text>

      {/* Input form */}
      <View style={styles.form}>
        <Text style={styles.label}>Start (lat, lon)</Text>
        <View style={styles.row}>
          <TextInput style={[styles.input,{flex:1}]} value={startLat}
            onChangeText={setStartLat} placeholder="Lat" placeholderTextColor="#555" keyboardType="numeric"/>
          <TextInput style={[styles.input,{flex:1,marginLeft:8}]} value={startLon}
            onChangeText={setStartLon} placeholder="Lon" placeholderTextColor="#555" keyboardType="numeric"/>
        </View>

        <Text style={styles.label}>Destination (lat, lon)</Text>
        <View style={styles.row}>
          <TextInput style={[styles.input,{flex:1}]} value={endLat}
            onChangeText={setEndLat} placeholder="Lat" placeholderTextColor="#555" keyboardType="numeric"/>
          <TextInput style={[styles.input,{flex:1,marginLeft:8}]} value={endLon}
            onChangeText={setEndLon} placeholder="Lon" placeholderTextColor="#555" keyboardType="numeric"/>
        </View>

        <View style={styles.toggleRow}>
          <Text style={styles.toggleLabel}>Health-sensitive routing (stricter AQI)</Text>
          <Switch value={healthSensitive} onValueChange={setHealthSensitive}
            trackColor={{ false:'#2d3147', true:'#1D9E75' }} thumbColor="#fff"/>
        </View>

        <TouchableOpacity style={styles.searchBtn} onPress={fetchAll} disabled={loading}>
          {loading ? <ActivityIndicator color="#fff"/> :
            <Text style={styles.searchBtnText}>Find safest route</Text>}
        </TouchableOpacity>
      </View>

      {/* Live conditions at destination */}
      {(traffic || pollution) && (
        <View style={styles.conditionsRow}>
          {traffic && (
            <View style={[styles.condCard, {flex:1}]}>
              <Text style={styles.condLabel}>Traffic now</Text>
              <Text style={[styles.condValue, {color: TRAFFIC_COLORS[traffic.congestion_level]||'#888'}]}>
                {traffic.label}
              </Text>
              <Text style={styles.condSub}>+{traffic.delay_minutes} min delay</Text>
            </View>
          )}
          {pollution && (
            <View style={[styles.condCard, {flex:1, marginLeft:8}]}>
              <Text style={styles.condLabel}>Air quality</Text>
              <Text style={[styles.condValue, {color: pollution.color||'#888'}]}>
                AQI {pollution.aqi}
              </Text>
              <Text style={styles.condSub}>{pollution.label}</Text>
            </View>
          )}
        </View>
      )}

      {/* Route results */}
      {routes && (
        <View style={{gap:12}}>
          <Text style={styles.resultsHeader}>
            {routes.total_options} routes · {routes.context?.is_night ? '🌙 Night mode' : '☀️ Day mode'}
            {routes.context?.is_rush_hour ? ' · 🚦 Rush hour' : ''}
          </Text>
          <RouteCard route={routes.recommended} isRecommended={true}/>
          {routes.alternatives?.map((r,i) => (
            <RouteCard key={i} route={r} isRecommended={false}/>
          ))}

          {/* Traffic incidents near destination */}
          {routes.traffic_incidents_near_destination?.length > 0 && (
            <View style={styles.incidentBox}>
              <Text style={styles.incidentTitle}>⚠ Traffic incidents near destination</Text>
              {routes.traffic_incidents_near_destination.map((inc, i) => (
                <Text key={i} style={styles.incidentItem}>
                  • {inc.type}: {inc.description}
                </Text>
              ))}
            </View>
          )}
        </View>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container:     { flex:1, backgroundColor:'#0f1117', padding:20 },
  header:        { fontSize:22, fontWeight:'700', color:'#e8e8e8', marginBottom:4 },
  subHeader:     { fontSize:13, color:'#888', marginBottom:20 },

  form:          { backgroundColor:'#1e2130', borderRadius:12, padding:16, marginBottom:12 },
  label:         { fontSize:12, color:'#888', marginBottom:6, marginTop:8 },
  row:           { flexDirection:'row' },
  input:         { backgroundColor:'#0f1117', borderRadius:8, padding:10,
                   color:'#e8e8e8', fontSize:14, borderWidth:0.5, borderColor:'#2d3147' },
  toggleRow:     { flexDirection:'row', alignItems:'center', justifyContent:'space-between',
                   marginTop:12, paddingVertical:4 },
  toggleLabel:   { fontSize:13, color:'#aaa', flex:1, marginRight:8 },
  searchBtn:     { marginTop:14, backgroundColor:'#378ADD', borderRadius:10,
                   padding:14, alignItems:'center' },
  searchBtnText: { fontSize:15, fontWeight:'600', color:'#fff' },

  conditionsRow: { flexDirection:'row', marginBottom:12 },
  condCard:      { backgroundColor:'#1e2130', borderRadius:10, padding:12,
                   borderWidth:0.5, borderColor:'#2d3147' },
  condLabel:     { fontSize:11, color:'#555', marginBottom:4 },
  condValue:     { fontSize:16, fontWeight:'600' },
  condSub:       { fontSize:11, color:'#888', marginTop:2 },

  resultsHeader: { fontSize:13, color:'#888', marginBottom:4 },

  routeCard:     { backgroundColor:'#1e2130', borderRadius:12, padding:14,
                   borderWidth:0.5, borderColor:'#2d3147' },
  routeCardBest: { borderColor:'#378ADD', borderWidth:1 },
  bestBadge:     { alignSelf:'flex-start', backgroundColor:'#378ADD22',
                   paddingHorizontal:10, paddingVertical:3, borderRadius:20, marginBottom:8 },
  bestBadgeText: { fontSize:11, color:'#378ADD', fontWeight:'600' },
  routeHeader:   { flexDirection:'row', justifyContent:'space-between',
                   alignItems:'center', marginBottom:10 },
  routeName:     { fontSize:15, fontWeight:'600', color:'#e8e8e8' },
  riskBadge:     { paddingHorizontal:10, paddingVertical:3, borderRadius:20, borderWidth:1 },
  riskText:      { fontSize:12, fontWeight:'600' },

  statsGrid:     { flexDirection:'row', flexWrap:'wrap', gap:8, marginBottom:10 },
  statItem:      { backgroundColor:'#0f1117', borderRadius:8, padding:8, minWidth:'30%', flex:1 },
  statLabel:     { fontSize:10, color:'#555', marginBottom:2 },
  statValue:     { fontSize:12, fontWeight:'500', color:'#ccc' },

  breakdownRow:  { marginBottom:8 },
  breakdownItem: { marginBottom:4 },
  breakdownLabel:{ fontSize:10, color:'#555', marginBottom:2 },
  breakdownBar:  { height:4, borderRadius:2, minWidth:4 },

  reasonBox:     { backgroundColor:'#1D9E7511', borderRadius:8, padding:10, marginTop:6 },
  reasonText:    { fontSize:12, color:'#1D9E75', lineHeight:18 },
  warningBox:    { backgroundColor:'#EF9F2711', borderRadius:8, padding:10, marginTop:6 },
  warningText:   { fontSize:12, color:'#EF9F27', lineHeight:18 },

  incidentBox:   { backgroundColor:'#E24B4A11', borderRadius:10, padding:12,
                   borderWidth:0.5, borderColor:'#E24B4A33' },
  incidentTitle: { fontSize:13, fontWeight:'600', color:'#E24B4A', marginBottom:6 },
  incidentItem:  { fontSize:12, color:'#aaa', lineHeight:20 },
});
