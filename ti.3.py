import psycopg2
import random
import sys

DB_CONFIG = {
    'host': 'localhost',
    'port': 5432,
    'database': 'markov_db',
    'user': 'postgres',
    'password': '243612'
}

GENERATION_LENGTH = 500
MAX_CHAIN_LENGTH = 14
STATE_BUFFER_SIZE = 14
class TextGenerator:
    def init(self, database_config):
        self.database_config = database_config
    def get_transitions(self, state_pattern, chain_length):
        connection = psycopg2.connect(**self.database_config)
        cursor = connection.cursor()
        query = """
            SELECT next_char, probability 
            FROM markov_chains 
            WHERE chain_length = %s AND state = %s
        """
        cursor.execute(query, (chain_length, state_pattern))
        transitions = cursor.fetchall()
        cursor.close()
        connection.close()
        return transitions
    def choose_next_char(self, transitions, temperature):
        characters = [t[0] for t in transitions]
        probabilities = [t[1] for t in transitions]
        if temperature < 1.0:
            max_probability = max(probabilities)
            best_chars = [c for c, p in zip(characters, probabilities) if p == max_probability]
            return random.choice(best_chars)
        elif temperature > 1.0:
            return random.choice(characters)
        else:
            random_value = random.random()
            cumulative_probability = 0
            for char, prob in zip(characters, probabilities):
                cumulative_probability += prob
                if random_value <= cumulative_probability:
                    return char
            return characters[-1]
    def generate_text(self, length, temperature):
        generated_text = ""
        state_window = ""
        for position in range(length):
            found_transition = False
            for chain_length in range(min(len(state_window), MAX_CHAIN_LENGTH), 0, -1):
                current_state = state_window[-chain_length:]
                transitions = self.get_transitions(current_state, chain_length)
                if transitions:
                    next_char = self.choose_next_char(transitions, temperature)
                    generated_text += next_char
                    state_window = generated_text[-STATE_BUFFER_SIZE:] if len(generated_text) >= STATE_BUFFER_SIZE else generated_text
                    found_transition = True
                    break
            if not found_transition:
                generated_text += " "
                state_window = generated_text[-STATE_BUFFER_SIZE:] if len(generated_text) >= STATE_BUFFER_SIZE else generated_text
            if (position + 1) % 50 == 0:
                progress_percent = (position + 1) / length * 100
                sys.stdout.write(f'\r{progress_percent:.0f}%')
                sys.stdout.flush()
        print('\r100%')
        return generated_text
    def format_text(self, text):
        if not text:
            return text
        formatted = text[0].upper() + text[1:]
        if formatted[-1] not in '.!?':
            formatted += '.'
        return formatted
    def run(self):
        try:
            while True:
                temperature_input = input("Температура (0.1-2.0, Enter=1.0): ").strip()
                temperature = float(temperature_input) if temperature_input else 1.0
                text = self.generate_text(GENERATION_LENGTH, temperature)
                text = self.format_text(text)
                print(f"{text}\n")
                continue_input = input("Again? (y/n): ").lower()
                if continue_input != 'y':
                    break
        except KeyboardInterrupt:
            print("\nПрограмма прервана")
        except Exception as error:
            print(f"Ошибка: {error}")
def main():
    generator = TextGenerator(DB_CONFIG)
    generator.run()
if name == "main":
    main()