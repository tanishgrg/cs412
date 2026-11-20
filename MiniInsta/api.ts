import AsyncStorage from '@react-native-async-storage/async-storage';

export const API = 'https://cs-webapps.bu.edu/tanishg/mini_insta/api';

// Retrieve the saved authentication token and profile ID.
export async function getAuth() {
  const token = await AsyncStorage.getItem('token');
  const profileId = await AsyncStorage.getItem('profile_id');

  return { token, profileId };
}

// Save authentication information after login.
export async function saveAuth(token: string, profileId: number) {
  await AsyncStorage.setItem('token', token);
  await AsyncStorage.setItem('profile_id', String(profileId));
}

// Remove authentication information when logging out.
export async function logout() {
  await AsyncStorage.multiRemove(['token', 'profile_id']);
}