/*
Name: Tanish Gurung
BU Username: tanishg
Email: tanishg@bu.edu
CS412 Assignment 9
Description: Defines the three navigation tabs for the DadJokes app.
*/

import { Tabs } from 'expo-router';

export default function TabLayout() {
  return (
    <Tabs>
      <Tabs.Screen
        name="index"
        options={{ title: 'DADJOKES TEST' }}
      />
      <Tabs.Screen
        name="jokes_list"
        options={{ title: 'All Jokes' }}
      />
      <Tabs.Screen
        name="add_joke"
        options={{ title: 'Add Joke' }}
      />
    </Tabs>
  );
}