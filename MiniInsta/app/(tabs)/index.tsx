import React, { useState, useCallback } from 'react';
import { useFocusEffect, router } from 'expo-router';
import {
  View,
  Text,
  Image,
  ScrollView,
  StyleSheet,
  Button,
} from 'react-native';

import { API, getAuth, logout } from '../../api';

export default function ProfileScreen() {
  const [profile, setProfile] = useState<any>(null);
  const [posts, setPosts] = useState<any[]>([]);
  const [error, setError] = useState('');

  useFocusEffect(
    useCallback(() => {
      async function loadProfile() {
        try {
          setError('');
          const { token, profileId } = await getAuth();

          if (!token || !profileId) {
            router.replace('/login');
            return;
          }

          const headers = {
            Authorization: `Token ${token}`,
          };

          const profileResponse = await fetch(
            `${API}/profile/${profileId}/`,
            { headers }
          );

          const postsResponse = await fetch(
            `${API}/profile/${profileId}/posts/`,
            { headers }
          );

          if (profileResponse.status === 401 ||
              postsResponse.status === 401) {
            await logout();
            router.replace('/login');
            return;
          }

          if (!profileResponse.ok || !postsResponse.ok) {
            throw new Error('Unable to load profile or posts.');
          }

          setProfile(await profileResponse.json());
          setPosts(await postsResponse.json());

        } catch (error) {
          console.log(error);
          setError('Unable to load profile.');
        }
      }

      loadProfile();
    }, [])
  );

  if (error) {
    return <Text>{error}</Text>;
  }

  if (!profile) {
    return <Text>Loading profile...</Text>;
  }

  return (
    <ScrollView style={styles.container}>
      <View style={styles.profile}>
        <Image
          source={{ uri: profile.profile_image_url }}
          style={styles.avatar}
        />

        <Text style={styles.name}>{profile.display_name}</Text>
        <Text>@{profile.username}</Text>
        <Text style={styles.bio}>{profile.bio_text}</Text>

        <Button
          title="Log Out"
          onPress={async () => {
            await logout();
            router.replace('/login');
          }}
        />
      </View>

      <Text style={styles.heading}>Posts</Text>

      {posts.map(post => (
        <View key={post.id} style={styles.post}>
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
  profile: {
    alignItems: 'center',
    padding: 20,
  },
  avatar: {
    width: 110,
    height: 110,
    borderRadius: 55,
  },
  name: {
    fontSize: 24,
    fontWeight: 'bold',
    marginTop: 10,
  },
  bio: {
    marginTop: 10,
    textAlign: 'center',
  },
  heading: {
    fontSize: 22,
    fontWeight: 'bold',
    padding: 15,
  },
  post: {
    margin: 15,
    borderBottomWidth: 1,
    borderColor: '#ddd',
    paddingBottom: 15,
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