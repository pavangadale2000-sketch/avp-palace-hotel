import json
import os
import sys
import unittest
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import app
from config import Config
from services import concierge_service


class TestConciergeFeature(unittest.TestCase):
    def setUp(self):
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = False
        self.client = app.test_client()

    def test_chat_rejects_empty_and_oversized_messages(self):
        """Empty or overly long prompts must return 400 validation errors."""
        res_empty = self.client.post('/guest/concierge/chat', json={'message': '   '})
        self.assertEqual(res_empty.status_code, 400)
        self.assertFalse(res_empty.get_json()['ok'])

        res_long = self.client.post('/guest/concierge/chat', json={'message': 'a' * 1001})
        self.assertEqual(res_long.status_code, 400)
        self.assertFalse(res_long.get_json()['ok'])

    def test_chat_missing_api_key_returns_503_gracefully(self):
        """When GEMINI_API_KEY is unset, the endpoint returns a clear 503 payload."""
        with patch.object(Config, 'GEMINI_API_KEY', ''), \
             patch.dict(os.environ, {'GEMINI_API_KEY': ''}, clear=False), \
             patch.object(concierge_service, 'genai', MagicMock()):
            res = self.client.post('/guest/concierge/chat', json={'message': 'Hello'})
            self.assertEqual(res.status_code, 503)
            data = res.get_json()
            self.assertFalse(data['ok'])
            self.assertFalse(data['configured'])
            self.assertIn('GEMINI_API_KEY', data['reply'])

    def test_search_available_rooms_tool_validation(self):
        """Room search tool must validate date ordering and past dates."""
        past = (date.today() - timedelta(days=2)).isoformat()
        tomorrow = (date.today() + timedelta(days=1)).isoformat()

        res_past = concierge_service.tool_search_available_rooms(past, tomorrow, 2)
        self.assertIn('error', res_past)

        res_order = concierge_service.tool_search_available_rooms(tomorrow, tomorrow, 2)
        self.assertIn('error', res_order)

        res_bad = concierge_service.tool_search_available_rooms('not-a-date', tomorrow, 2)
        self.assertIn('error', res_bad)

    def test_concierge_tool_calling_and_stateful_session(self):
        """
        Concierge endpoint must execute Gemini function_call steps, pass function_result
        with previous_interaction_id, persist interaction_id in session, and return room cards.
        """
        c_in = (date.today() + timedelta(days=2)).isoformat()
        c_out = (date.today() + timedelta(days=4)).isoformat()

        fake_rooms = [
            {
                'id': 3,
                'room_number': '103',
                'room_type_name': 'Deluxe',
                'floor': 1,
                'capacity': 2,
                'price_per_night': 4000.0,
                'amenities': 'King Bed, AC, Wi-Fi, Balcony',
                'description': 'Luxury Deluxe room',
            }
        ]

        turn1_response = SimpleNamespace(
            id='int_turn_1',
            steps=[
                SimpleNamespace(
                    type='function_call',
                    id='fc_1',
                    name='search_available_rooms',
                    arguments={
                        'check_in_date': c_in,
                        'check_out_date': c_out,
                        'guests_count': 2,
                    },
                )
            ],
            output_text=None,
        )
        turn2_response = SimpleNamespace(
            id='int_turn_2',
            steps=[SimpleNamespace(type='model_output')],
            output_text='Room 103 (Deluxe) is available for ₹4,000/night (₹8,000 total for 2 nights).',
        )
        turn3_response = SimpleNamespace(
            id='int_turn_3',
            steps=[SimpleNamespace(type='model_output')],
            output_text='Yes, breakfast can be ordered via 24/7 room service.',
        )

        mock_client = MagicMock()
        mock_client.interactions.create.side_effect = [
            turn1_response,
            turn2_response,
            turn3_response,
        ]

        with patch.object(Config, 'GEMINI_API_KEY', 'test-key'), \
             patch.object(concierge_service, 'genai', MagicMock()), \
             patch.object(concierge_service, '_create_genai_client', return_value=mock_client), \
             patch('services.concierge_service.get_available_rooms', return_value=fake_rooms):
            # First user turn (triggers function call + final answer)
            res1 = self.client.post(
                '/guest/concierge/chat',
                json={'message': f'Any room for 2 guests from {c_in} to {c_out}?'},
            )
            self.assertEqual(res1.status_code, 200)
            body1 = res1.get_json()
            self.assertTrue(body1['ok'])
            self.assertIn('Room 103', body1['reply'])
            self.assertEqual(len(body1['rooms']), 1)
            self.assertEqual(body1['rooms'][0]['room_number'], '103')
            self.assertEqual(body1['rooms'][0]['estimated_total'], 8000.0)
            self.assertIn('/guest/login', body1['rooms'][0]['booking_url'])

            # Verify function_result was passed back with previous_interaction_id
            second_call_kwargs = mock_client.interactions.create.call_args_list[1].kwargs
            self.assertEqual(second_call_kwargs['previous_interaction_id'], 'int_turn_1')
            self.assertEqual(second_call_kwargs['input'][0]['type'], 'function_result')
            self.assertEqual(second_call_kwargs['input'][0]['call_id'], 'fc_1')
            parsed_tool_output = json.loads(second_call_kwargs['input'][0]['result'][0]['text'])
            self.assertEqual(parsed_tool_output['count'], 1)

            # Second user turn reuses int_turn_2 from Flask session
            res2 = self.client.post(
                '/guest/concierge/chat',
                json={'message': 'Is room service available?'},
            )
            self.assertEqual(res2.status_code, 200)
            third_call_kwargs = mock_client.interactions.create.call_args_list[2].kwargs
            self.assertEqual(third_call_kwargs['previous_interaction_id'], 'int_turn_2')

            # Reset clears session conversation state
            reset_res = self.client.post('/guest/concierge/reset')
            self.assertEqual(reset_res.status_code, 200)
            with self.client.session_transaction() as sess:
                self.assertNotIn('concierge_interaction_id', sess)


if __name__ == '__main__':
    unittest.main()
