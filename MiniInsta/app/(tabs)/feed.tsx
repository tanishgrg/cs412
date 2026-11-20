import React, { useState, useCallback } from 'react';
import { useFocusEffect, router } from 'expo-router';
import {
  View,
  Text,
  Image,
  ScrollView,
  StyleSheet,
} from 'react-native';

import { API, getAuth, logout } from '../../api';

export default function FeedScreen() {
  const [posts, setPosts] = useState<any[]>([]);
  const [error, setError] = useState('');

  useFocusEffect(
    useCallback(() => {
      async function loadFeed() {
        try {
          setError('');
          const { token, profileId } = await getAuth();

          if (!token || !profileId) {
            router.replace('/login');
            return;
          }

          const response = await fetch(
            `${API}/profile/${profileId}/feed/`,
            {
              headers: {
                Authorization: `Token ${token}`,
              },
            }
          );

          if (response.status === 401) {
            await logout();
            router.replace('/login');
            return;
          }

          if (!response.ok) {
            throw new Error('Unable to load feed.');
          }

          setPosts(await response.json());

        } catch (error) {
          console.log(error);
          setError('Unable to load feed.');
        }
      }

      loadFeed();
    }, [])
  );

  return (
    <ScrollView style={styles.container}>
      <Text style={styles.heading}>Your Feed</Text>

      {error ? (
        <Text style={styles.empty}>{error}</Text>
      ) : posts.length === 0 ? (
        <Text style={styles.empty}>
          No posts in your feed yet.
        </Text>
      ) : null}

      {posts.map(post => (
        <View key={post.id} style={styles.post}>
          <View style={styles.user}>
            <Image
              source={{ uri: post.profile.profile_image_url }}
              style={styles.avatar}
            />

            <Text style={styles.username}>
              {post.profile.username}
            </Text>
          </View>

          {post.photos.map((photo: any) => (
            <Image
              key={photo.id}
              source={{ uri: photo.image_url }}
              style={styles.photo}
            />
          ))}

          <Text style={styles.caption}>{post.caption}</Text>
        </View>
      ))}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#fff',
  },
  heading: {
    fontSize: 24,
    fontWeight: 'bold',
    padding: 15,
  },
  empty: {
    textAlign: 'center',
    padding: 20,
  },
  post: {
    padding: 15,
    borderBottomWidth: 1,
    borderColor: '#ddd',
  },
  user: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 10,
  },
  avatar: {
    width: 40,
    height: 40,
    borderRadius: 20,
  },
  username: {
    fontWeight: 'bold',
    marginLeft: 10,
    fontSize: 16,
  },
  photo: {
    width: '100%',
    height: 300,
    borderRadius: 8,
    marginBottom: 10,
  },
  caption: {
    fontSize: 16,
  },
});