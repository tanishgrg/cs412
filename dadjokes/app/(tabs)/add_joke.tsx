/*
Name: Tanish Gurung
BU Username: tanishg
Email: tanishg@bu.edu
CS412 Assignment 9
Description: Allows users to submit a new joke to the Django REST API.
*/

import React, { useState } from 'react';
import {
  View, Text, TextInput, TouchableOpacity, Alert
} from 'react-native';
import { styles } from '../../assets/my_styles';

const API = 'https://cs-webapps.bu.edu/tanishg/dadjokes/api';

export default function AddJokeScreen() {
  const [text, setText] = useState('');
  const [contributor, setContributor] = useState('');
  const [submitting, setSubmitting] = useState(false);

  async function submitJoke() {
    if (!text.trim() || !contributor.trim()) {
      Alert.alert('Error', 'Please fill in both fields.');
      return;
    }

    setSubmitting(true);

    try {
      console.log('Sending POST to:', `${API}/jokes`);

      const response = await fetch(`${API}/jokes`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          text: text.trim(),
          contributor: contributor.trim()
        })
      });

      console.log('Response status:', response.status);

      if (!response.ok) {
        throw new Error('Failed to submit joke');
      }

      Alert.alert('Success', 'Joke added successfully!');
      setText('');
      setContributor('');
    } catch (error) {
      console.log('POST error:', error);
      Alert.alert('Error', 'Could not submit joke.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <View style={styles.container}>
      <Text style={styles.titleText}>Add a Dad Joke</Text>

      <Text>Your Joke:</Text>
      <TextInput
        style={styles.input}
        placeholder="Enter a funny joke..."
        multiline
        value={text}
        onChangeText={setText}
      />

      <Text>Your Name:</Text>
      <TextInput
        style={styles.input}
        placeholder="Contributor name"
        value={contributor}
        onChangeText={setContributor}
      />

      <TouchableOpacity
        style={styles.button}
        onPress={submitJoke}
        disabled={submitting}
      >
        <Text style={styles.buttonText}>
          {submitting ? 'Submitting...' : 'Submit Joke'}
        </Text>
      </TouchableOpacity>
    </View>
  );
}