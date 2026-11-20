import React, { useState } from 'react';
import { router } from 'expo-router';
import {
  View,
  Text,
  TextInput,
  TouchableOpacity,
  Alert,
  StyleSheet,
} from 'react-native';

import { API, getAuth, logout } from '../../api';

export default function CreateScreen() {
  const [caption, setCaption] = useState('');
  const [imageUrl, setImageUrl] = useState('');

  async function createPost() {
    try {
      const { token, profileId } = await getAuth();

      if (!token || !profileId) {
        router.replace('/login');
        return;
      }

      const response = await fetch(
        `${API}/profile/${profileId}/posts/`,
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Authorization: `Token ${token}`,
          },
          body: JSON.stringify({
            caption: caption,
            image_url: imageUrl,
          }),
        }
      );

      if (response.status === 401) {
        await logout();
        router.replace('/login');
        return;
      }

      if (response.ok) {
        Alert.alert('Success', 'Your post was created!');
        setCaption('');
        setImageUrl('');
      } else {
        Alert.alert('Error', await response.text());
      }

    } catch (error) {
      Alert.alert('Error', 'Could not connect to server.');
    }
  }

  return (
    <View style={styles.container}>
      <Text style={styles.heading}>Create a Post</Text>

      <Text style={styles.label}>Caption</Text>

      <TextInput
        style={styles.input}
        placeholder="Write a caption..."
        value={caption}
        onChangeText={setCaption}
        multiline
      />

      <Text style={styles.label}>Image URL</Text>

      <TextInput
        style={styles.input}
        placeholder="https://..."
        value={imageUrl}
        onChangeText={setImageUrl}
        autoCapitalize="none"
        keyboardType="url"
      />

      <TouchableOpacity
        style={styles.button}
        onPress={createPost}
      >
        <Text style={styles.buttonText}>Publish Post</Text>
      </TouchableOpacity>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    padding: 20,
    backgroundColor: '#fff',
  },
  heading: {
    fontSize: 26,
    fontWeight: 'bold',
    marginBottom: 25,
  },
  label: {
    fontSize: 16,
    fontWeight: 'bold',
    marginBottom: 8,
  },
  input: {
    borderWidth: 1,
    borderColor: '#ccc',
    borderRadius: 8,
    padding: 12,
    marginBottom: 20,
    fontSize: 16,
  },
  button: {
    backgroundColor: '#2563eb',
    padding: 15,
    borderRadius: 8,
    alignItems: 'center',
  },
  buttonText: {
    color: '#fff',
    fontWeight: 'bold',
    fontSize: 16,
  },
});