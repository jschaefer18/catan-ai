import os
import unittest

os.environ['DATABASE_URL'] = 'sqlite:///:memory:'

from web_server import app


class WebApiActionTests(unittest.TestCase):
    def setUp(self):
        app.config['TESTING'] = False
        self.client = app.test_client()

    def test_illegal_human_action_returns_400_and_keeps_saved_state(self):
        created = self.client.post('/api/games', json={
            'players': ['HUMAN', 'CATAN_AI'],
            'map_template': 'BASE',
        })
        self.assertEqual(created.status_code, 200)
        game_id = created.get_json()['game_id']
        state_url = f'/api/games/{game_id}/states/latest'
        action_url = f'/api/games/{game_id}/actions'

        initial = self.client.get(state_url).get_json()
        legal_action = initial['current_playable_actions'][0]
        self.assertEqual(self.client.post(action_url, json=legal_action).status_code, 200)

        view = self.client.get(state_url).get_json()
        for _ in range(20):
            if view['current_color'] == 'RED':
                break
            self.assertEqual(self.client.post(action_url, json={}).status_code, 200)
            view = self.client.get(state_url).get_json()
        self.assertEqual(view['current_color'], 'RED')

        fields = (
            'board', 'player_state', 'buildings_by_color', 'num_turns',
            'current_prompt', 'current_playable_actions', 'current_trade',
        )
        before = {field: view.get(field) for field in fields}
        rejected = self.client.post(action_url, json=['RED', 'BUILD_CITY', 0])
        refreshed = self.client.get(state_url).get_json()

        self.assertEqual(rejected.status_code, 400)
        self.assertEqual({field: refreshed.get(field) for field in fields}, before)


if __name__ == '__main__':
    unittest.main()
