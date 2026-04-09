/**
 * App.js — SafeCity AI Mobile App Entry Point
 *
 * Sets up bottom tab navigation with 3 screens:
 *   - SOS (Panic Button)
 *   - Safe Route
 *   - Guardians
 *
 * Setup:
 *   npm install @react-navigation/native @react-navigation/bottom-tabs
 *   npm install react-native-screens react-native-safe-area-context
 *   npm install expo-location @react-native-async-storage/async-storage
 *   npx expo start
 */

import React from 'react';
import { StatusBar } from 'react-native';
import { NavigationContainer } from '@react-navigation/native';
import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import PanicButton   from './PanicButton';
import SafeRoute     from './SafeRoute';
import GuardianTrack from './GuardianTrack';

const Tab = createBottomTabNavigator();

// Simple text-based tab icons (no icon library needed)
const TAB_ICONS = {
  SOS:       '🆘',
  'Safe Route': '🗺️',
  Guardians: '👥',
};

export default function App() {
  return (
    <SafeAreaProvider>
      <StatusBar barStyle="light-content" backgroundColor="#0f1117" />
      <NavigationContainer>
        <Tab.Navigator
          screenOptions={({ route }) => ({
            headerShown: false,
            tabBarStyle: {
              backgroundColor: '#1e2130',
              borderTopColor:  '#2d3147',
              borderTopWidth:  0.5,
              paddingBottom:   8,
              paddingTop:      6,
              height:          60,
            },
            tabBarLabelStyle: {
              fontSize:   11,
              fontWeight: '500',
            },
            tabBarActiveTintColor:   '#378ADD',
            tabBarInactiveTintColor: '#555',
            tabBarIcon: ({ focused }) => {
              const icon = TAB_ICONS[route.name] || '•';
              return (
                <React.Fragment>
                  {/* Render emoji as text — works without any icon library */}
                  {React.createElement(
                    require('react-native').Text,
                    { style: { fontSize: 20, opacity: focused ? 1 : 0.5 } },
                    icon,
                  )}
                </React.Fragment>
              );
            },
          })}
        >
          <Tab.Screen name="SOS"        component={PanicButton}   />
          <Tab.Screen name="Safe Route" component={SafeRoute}     />
          <Tab.Screen name="Guardians"  component={GuardianTrack} />
        </Tab.Navigator>
      </NavigationContainer>
    </SafeAreaProvider>
  );
}
