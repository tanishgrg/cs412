/*
Name: Tanish Gurung
BU Username: tanishg
Email: tanishg@bu.edu
CS412 Assignment 9
Description: Displays a random joke and picture from the Django REST API.
*/

import React, { useEffect, useState } from 'react';
import {
  View, Text, Image, TouchableOpacity,
  ActivityIndicator, Alert
} from 'react-native';
import { styles } from '../../assets/my_styles';

const API = 'https://cs-webapps.bu.edu/tanishg/dadjokes/api';

type Joke = {
  id: number;
  text: string;
  contributor: string;
};

type Picture = {
  id: number;
  image_url: string;
};

export default function IndexScreen() {
  const [joke, setJoke] = useState<Joke | null>(null);
  const [picture, setPicture] = useState<Picture | null>(null);
  const [loading, setLoading] = useState(true);

  async function loadRandom() {
    setLoading(true);

    try {
      const [jokeResponse, pictureResponse] = await Promise.all([
        fetch(`${API}/random`),
        fetch(`${API}/random_picture`)
      ]);

      if (!jokeResponse.ok || !pictureResponse.ok) {
        throw new Error('Failed to retrieve data');
      }

      setJoke(await jokeResponse.json());
      setPicture(await pictureResponse.json());
    } catch (error) {
      console.log('API error:', error);
      Alert.alert('Error', 'Could not load joke or picture.');
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadRandom();
  }, []);

  return (
    <View style={styles.container}>
      <Text style={styles.titleText}>Dad Jokes 😂</Text>

      {loading ? (
        <ActivityIndicator size="large" />
      ) : (
        <>
          <Text style={styles.jokeText}>{joke?.text}</Text>
          <Text style={styles.contributor}>
            By {joke?.contributor}
          </Text>

          {picture && (
            <Image
              source={{ uri: picture.image_url }}
              style={styles.image}
            />
          )}
        </>
      )}

      <TouchableOpacity
        style={styles.button}
        onPress={loadRandom}
      >
        <Text style={styles.buttonText}>Another Joke!</Text>
      </TouchableOpacity>
    </View>
  );
}