import sys
import time
import pygame
from obj_learn import Player, Obstacle, CollisionResolver
from obj_learn import World, Boundary


# Initialize Pygame
pygame.init()

# Screen settings
size = width, height = 1920, 1080
screen = pygame.display.set_mode(size)
pygame.display.set_caption("Physics Runner Game")

# Load background
background_image = pygame.image.load("background.png")
background_image = pygame.transform.scale(background_image, screen.get_size()).convert()

# Timing
clock = pygame.time.Clock()
dt = 1 / 60

# World setup
world = World(size=size, dt=dt, gravity_acc=(0, 1000))

# Actor list and player
actor_list = []
player = Player(pos=(100, 600), vel=(400, 0), world=world, radius=50, drawer=None, restitution=0.7)
actor_list.append(player)

# Floor and walls
bottom = Boundary(normal=(0, 1), point_included=(0, height), world=world, actor_list=actor_list)
top = Boundary(normal=(0, -1), point_included=(0, 0), world=world, actor_list=actor_list)
boundaries = [bottom, top]
actor_list.append(bottom)
actor_list.append(top)

# Collision Resolver
resolver = CollisionResolver(world, actor_list, player)
actor_list.append(resolver)

# Countdown timer
start_time = time.time()
font = pygame.font.Font(None, 180)
started = False

def draw_countdown():
    countdown_time = 3
    elapsed = time.time() - start_time
    if elapsed < countdown_time:
        count = str(countdown_time - int(elapsed))
        text = font.render(count, True, pygame.Color("white"))
        rect = text.get_rect(center=(width // 2, height // 2))
        screen.blit(text, rect)
        return False
    return True

# Obstacle
click_count = 0

# Main loop
running = True

while running:
    screen.fill((0, 0, 0))
    dt = clock.tick(60) / 1000
    #print(player.vel.y)

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            running = False
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and click_count < 10:
            pos = pygame.mouse.get_pos()
            obstacle = Obstacle( pos=pos, world=world, pattern_type = ( click_count % 5 ) )
            actor_list.append(obstacle)
            click_count += 1
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_SPACE:
                player.jump()
                

    # Countdown
    if not started:
        started = draw_countdown()
        pygame.display.flip()
        continue

    # Update actors
    for actor in actor_list:
        actor.update()
    
    # Put background
    screen.blit(background_image, (0, 0))

    # Game over
    if resolver.counter >= resolver.health:
        game_over_text = font.render("Game Over! Press esc to exit.", True, pygame.Color("red"))
        rect = game_over_text.get_rect(center=(width // 2, height // 2))
        screen.blit(game_over_text, rect)
        actor_list = []

    # Draw everything
    for actor in actor_list:
        actor.draw(screen)

    pygame.display.flip()

pygame.quit()
sys.exit()
