/*
Name: Tanish Gurung
BU Username: tanishg
Email: tanishg@bu.edu
CS412 Assignment 9
Description: Shared styles for the DadJokes mobile application.
*/

import { StyleSheet } from 'react-native';

export const styles = StyleSheet.create({
  container: {
    flex: 1,
    padding: 20,
    backgroundColor: '#FFF8E7',
  },
  titleText: {
    fontSize: 28,
    fontWeight: 'bold',
    marginBottom: 20,
    color: '#333',
  },
  jokeText: {
    fontSize: 20,
    marginBottom: 15,
    color: '#333',
  },
  contributor: {
    fontSize: 14,
    color: '#666',
    marginBottom: 20,
  },
  image: {
    width: '100%',
    height: 260,
    borderRadius: 12,
    marginBottom: 20,
  },
  button: {
    backgroundColor: '#3478F6',
    padding: 15,
    borderRadius: 10,
    marginTop: 12,
  },
  buttonText: {
    color: 'white',
    textAlign: 'center',
    fontSize: 17,
    fontWeight: 'bold',
  },
  input: {
    borderWidth: 1,
    borderColor: '#AAA',
    padding: 12,
    borderRadius: 8,
    marginBottom: 15,
    backgroundColor: 'white',
  },
  jokeCard: {
    backgroundColor: 'white',
    padding: 15,
    borderRadius: 10,
    marginBottom: 12,
  },
});