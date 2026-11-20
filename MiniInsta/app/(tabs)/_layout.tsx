import React, { useState, useEffect } from 'react';
import { Tabs, Redirect } from 'expo-router';
import FontAwesome from '@expo/vector-icons/FontAwesome';
import { getAuth } from '../../api';

export default function TabLayout() {
  const [authenticated, setAuthenticated] =
    useState<boolean | null>(null);

  useEffect(() => {
    getAuth().then(({ token, profileId }) => {
      setAuthenticated(!!token && !!profileId);
    });
  }, []);

  if (authenticated === null) {
    return null;
  }

  if (!authenticated) {
    return <Redirect href="/login" />;
  }

  return (
    <Tabs screenOptions={{ tabBarActiveTintColor: '#2563eb' }}>
      <Tabs.Screen
        name="index"
        options={{
          title: 'Profile',
          tabBarIcon: ({ color }) => (
            <FontAwesome name="user" size={24} color={color} />
          ),
        }}
      />

      <Tabs.Screen
        name="feed"
        options={{
          title: 'Feed',
          tabBarIcon: ({ color }) => (
            <FontAwesome name="home" size={24} color={color} />
          ),
        }}
      />

      <Tabs.Screen
        name="create"
        options={{
          title: 'Create Post',
          tabBarIcon: ({ color }) => (
            <FontAwesome name="plus-square" size={24} color={color} />
          ),
        }}
      />
    </Tabs>
  );
}