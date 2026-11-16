/*
Name: Tanish Gurung
BU Username: tanishg
Email: tanishg@bu.edu
CS412 Assignment 9
Description: Retrieves and displays all jokes from the Django REST API.
*/

import React, { useCallback, useState } from 'react';
import { View, Text, FlatList, Alert } from 'react-native';
import { useFocusEffect } from 'expo-router';
import { styles } from '../../assets/my_styles';

const API = 'https://cs-webapps.bu.edu/tanishg/dadjokes/api';

type Joke = {
  id: number;
  text: string;
  contributor: string;
};

export default function JokeListScreen() {
  const [jokes, setJokes] = useState<Joke[]>([]);

  useFocusEffect(
    useCallback(() => {
      let active = true;

      async function loadJokes() {
        try {
          const response = await fetch(`${API}/jokes`);

          if (!response.ok) {
            throw new Error('Failed to load jokes');
          }

          const data = await response.json();
          if (active) {
            setJokes(data);
          }
        } catch (error) {
          console.log('API error:', error);
          Alert.alert('Error', 'Could not load jokes.');
        }
      }

      loadJokes();

      return () => {
        active = false;
      };
    }, [])
  );

  return (
    <View style={styles.container}>
      <Text style={styles.titleText}>All Dad Jokes</Text>

      <FlatList
        data={jokes}
        keyExtractor={(item) => item.id.toString()}
        renderItem={({ item }) => (
          <View style={styles.jokeCard}>
            <Text style={styles.jokeText}>{item.text}</Text>
            <Text style={styles.contributor}>
              By {item.contributor}
            </Text>
          </View>
        )}
      />
    </View>
  );
}